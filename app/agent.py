# -*- coding: utf-8 -*-
"""Bounded ReAct-style agent for the Studio.

The model chooses tools by returning JSON; Python executes the tools and feeds
observations back. With allow_execute=True the agent can operate the project
(create jobs, list/cancel/retry jobs, create projects, add knowledge). With
allow_execute=False it is restricted to advice + a draft job for human review.
"""
import json
from typing import Any, Dict, List, Optional

from . import ai, comfy, db, jobs, rag

AGENT_SYSTEM = """你是 Anime Studio 的项目自动化 Agent，可以直接查看和操作当前工作室项目。

可用工具：
1. search_knowledge: 检索提示词/角色/LoRA 知识库。参数 {"query": "...", "top_k": 4}
2. inspect_workspace: 查看本地项目、可用底模、LoRA、角色数量和 AI 配置。参数 {}
3. expand_prompt: 调用提示词工程师把中文想法扩写成英文 positive/negative。参数 {"idea": "...", "mode": "character|anime|style|tags|scene", "use_rag": true}
4. list_jobs: 查看最近任务。参数 {}
5. get_job_status: 查询任务状态。参数 {"job_id": 1}
6. create_job: 直接创建并提交出图任务（需要允许执行权限）。参数 {"name": "...", "project_id": 1, "prompts": ["..."], "repeat": 1, "params": {"width": 1216, "height": 832, "steps": 30, "cfg": 5.5, "model": "auto", "lora_name": "none", "lora_strength": 0.8}}
7. cancel_job: 取消排队/运行中的任务。参数 {"job_id": 1}
8. retry_job: 重试失败任务。参数 {"job_id": 1}
9. create_project: 新建项目。参数 {"name": "...", "description": "..."}
10. add_knowledge: 向知识库添加文档。参数 {"name": "...", "content": "..."}
11. propose_job: 仅生成待人工确认草稿（没有允许执行权限时使用）。参数 {"name": "...", "project_id": 1, "prompts": ["..."], "repeat": 1, "params": {...}}
12. finish: 结束并给用户中文总结。参数 {"answer": "..."}

规则：
- 每轮只输出一个 JSON 对象，不要 Markdown 代码块：
  {"thought": "简短思考", "action": "工具名", "args": {...}}
- 先检索或查看工作区；有允许执行权限时可以直接 create_job 操作项目，没有权限时只能 propose_job。
- 不要凭空说已经出图；只有 create_job 返回 job_id 才表示任务真的入队。
- 提示词尽量保留用户指定的角色标签；不确定角色用哪个 LoRA 时不要猜，使用 model=auto、lora_name=none 或先查工作区。
- 只能使用 inspect_workspace 返回的本机底模/LoRA 名称，或用户明确给出的名称；不要假设某个角色 LoRA 在别人机器上存在。
- 最多 6 步；信息足够就调用 finish。
"""

ALLOWED_PARAM_KEYS = ("model", "width", "height", "steps", "cfg", "sampler_name", "scheduler",
                      "hires_fix", "hires_scale", "hires_denoise", "lora_name", "lora_strength",
                      "seed_mode", "base_seed")


def parse_action(raw: str) -> Optional[Dict[str, Any]]:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    candidates = [text]
    a, b = text.find("{"), text.rfind("}")
    if a != -1 and b > a:
        candidates.append(text[a:b + 1])
    for cand in candidates:
        try:
            data = json.loads(cand)
            if isinstance(data, dict) and data.get("action"):
                return data
        except Exception:
            continue
    return None


def _clip(text: Any, n: int = 700) -> str:
    s = str(text)
    return s if len(s) <= n else s[:n] + "…"


def _inspect_workspace() -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "projects": [{"id": p["id"], "name": p["name"]} for p in db.list_projects()],
        "ai_configured": ai.is_configured(),
        "characters": [],
        "models": [], "auto_model": None, "loras": [],
        "knowledge_docs": len(db.list_knowledge_docs()),
    }
    try:
        with db.connect() as conn:
            rows = conn.execute("SELECT name, lora, base_family FROM character_cards ORDER BY id LIMIT 12").fetchall()
            out["characters"] = [dict(r) for r in rows]
            out["character_count"] = int(conn.execute("SELECT COUNT(*) FROM character_cards").fetchone()[0])
    except Exception:
        pass
    try:
        models = comfy.get_checkpoints()
        out["models"] = [{"name": m["name"], "family": m["family"]} for m in models[:8]]
        out["auto_model"] = comfy.auto_checkpoint(models)
    except Exception as exc:
        out["models_error"] = str(exc)
    try:
        out["loras"] = comfy.get_loras()[:12]
    except Exception:
        pass
    return out


def _normalize_draft(args: Dict[str, Any], goal: str, project_id: Optional[int]) -> Dict[str, Any]:
    prompts = args.get("prompts") or []
    if isinstance(prompts, str):
        prompts = [prompts]
    prompts = [str(p).strip() for p in prompts if str(p).strip()][:10]
    if not prompts:
        raise ValueError("prompts 不能为空")
    params = args.get("params") if isinstance(args.get("params"), dict) else {}
    clean_params = {k: v for k, v in params.items() if k in ALLOWED_PARAM_KEYS}
    defaults = {
        "model": "auto", "width": 1216, "height": 832, "steps": 30, "cfg": 5.5,
        "sampler_name": "euler_ancestral", "scheduler": "normal", "hires_fix": True,
        "hires_scale": 1.35, "hires_denoise": 0.4, "lora_name": "none", "lora_strength": 0.8,
        "seed_mode": "random", "base_seed": 0,
    }
    defaults.update(clean_params)
    pid = args.get("project_id") or project_id
    try:
        pid = int(pid)
    except Exception:
        pid = None
    return {
        "name": str(args.get("name") or "Agent 方案")[:100],
        "project_id": pid,
        "prompts": prompts,
        "params": defaults,
        "repeat": max(1, min(8, int(args.get("repeat") or 1))),
    }


def _list_jobs() -> List[Dict[str, Any]]:
    with db.connect() as conn:
        rows = conn.execute(
            "SELECT id, name, status, total, done, failed, created_at FROM jobs ORDER BY id DESC LIMIT 10"
        ).fetchall()
        return [dict(r) for r in rows]


def _create_real_job(draft: Dict[str, Any], user: Dict[str, Any]) -> Dict[str, Any]:
    pid = draft.get("project_id")
    if not pid:
        raise ValueError("缺少 project_id")
    models = comfy.get_checkpoints()
    names = [m["name"] for m in models]
    params = draft.get("params") or {}
    requested = params.get("model") or "auto"
    if requested == "auto":
        resolved = comfy.auto_checkpoint(models)
        if not resolved:
            raise ValueError("本机没有可用底模")
    else:
        resolved = requested
        if names and resolved not in names:
            raise ValueError("所选底模未在本机检测到")
    fam = next((m["family"] for m in models if m["name"] == resolved), "Unknown")
    character = db.match_character("\n".join(draft.get("prompts") or []))
    loras = comfy.get_loras()
    lora_name = params.get("lora_name") or "none"
    lora_strength = float(params.get("lora_strength", 0.8))
    lora_source = "manual" if lora_name not in ("none", "") else "none"
    if lora_name in ("none", "") and character and character.get("lora") not in ("none", "", None) and character["lora"] in loras:
        lora_name = character["lora"]; lora_strength = float(character.get("lora_strength", 0.8)); lora_source = "character-card"
    payload = {
        "model": resolved, "model_requested": requested, "model_family": fam,
        "character_name": character["name"] if character else "",
        "lora_name": lora_name, "lora_strength": lora_strength, "lora_source": lora_source,
        "width": int(params.get("width", 1216)), "height": int(params.get("height", 832)),
        "steps": int(params.get("steps", 30)), "cfg": float(params.get("cfg", 5.5)),
        "sampler_name": params.get("sampler_name") or "euler_ancestral",
        "scheduler": params.get("scheduler") or "normal",
        "hires_fix": bool(params.get("hires_fix", True)),
        "hires_scale": float(params.get("hires_scale", 1.35)),
        "hires_denoise": float(params.get("hires_denoise", 0.4)),
        "expand_prompt": False, "expand_mode": "none",
        "seed_mode": params.get("seed_mode") or "random", "base_seed": int(params.get("base_seed", 0)),
        "from_agent": True,
    }
    jid = jobs.create_job(pid, draft.get("name") or "Agent 任务", draft.get("prompts") or [], payload, user, repeat=draft.get("repeat", 1))
    return {"job_id": jid, "status": "queued", "total": len(draft.get("prompts") or []) * int(draft.get("repeat", 1)), "draft": draft}


def run(goal: str, project_id: Optional[int], user: Dict[str, Any], max_steps: int = 6, allow_execute: bool = False) -> Dict[str, Any]:
    goal = (goal or "").strip()
    if not goal:
        raise ValueError("goal 不能为空")
    if not ai.is_configured():
        raise RuntimeError("尚未配置 LLM API：请管理员先到「AI 提示词」设置 Base URL、API Key 和模型")
    max_steps = max(1, min(10, int(max_steps)))
    system_prompt = AGENT_SYSTEM + ("\n当前权限：允许直接执行项目操作（create_job / cancel_job / retry_job 可用）。" if allow_execute else "\n当前权限：只读与草稿模式；不能 create_job / cancel_job / retry_job。")
    messages: List[Dict[str, str]] = [{"role": "user", "content": "用户目标：%s\n当前项目 ID：%s" % (goal, project_id if project_id is not None else "未指定")}]
    trace: List[Dict[str, Any]] = []
    draft: Dict[str, Any] = {}
    final = ""
    status = "max_steps"
    for step in range(max_steps):
        try:
            reply = ai.chat(messages, system=system_prompt).get("reply", "")
        except Exception as exc:
            trace.append({"step": step + 1, "action": "llm_error", "error": str(exc)})
            final = "LLM 调用失败：" + str(exc)
            status = "failed"
            break
        action = parse_action(reply)
        if not action:
            messages.append({"role": "assistant", "content": reply})
            messages.append({"role": "user", "content": "Observation: 输出不是合法 JSON。请只输出 {\"thought\":...,\"action\":...,\"args\":...}"})
            trace.append({"step": step + 1, "action": "invalid_json", "raw": _clip(reply, 300)})
            continue
        act = str(action.get("action") or "")
        args = action.get("args") if isinstance(action.get("args"), dict) else {}
        thought = str(action.get("thought") or "")
        observation: Any = None
        ok = True
        if act == "search_knowledge":
            r = rag.retrieve(str(args.get("query") or goal), int(args.get("top_k") or 4))
            observation = {"mode": r["mode"], "hits": [{
                "doc_id": h["doc_id"], "doc_name": h["doc_name"], "chunk_index": h["chunk_index"],
                "score": h["score"], "text": h["text"][:350],
            } for h in r["hits"]]}
        elif act == "inspect_workspace":
            observation = _inspect_workspace()
        elif act == "expand_prompt":
            try:
                res = ai.expand_prompt(str(args.get("idea") or goal), str(args.get("mode") or "character"),
                                       use_rag=bool(args.get("use_rag", True)))
                observation = {k: res.get(k) for k in ("positive", "negative", "notes", "sources", "engine")}
            except Exception as exc:
                observation = {"error": str(exc)}
                ok = False
        elif act == "propose_job":
            try:
                draft = _normalize_draft(args, goal, project_id)
                observation = {"saved": True, "draft": draft, "note": "草稿已保存，等待人工确认后才会进入队列"}
            except Exception as exc:
                observation = {"error": str(exc)}
                ok = False
        elif act == "list_jobs":
            observation = {"jobs": _list_jobs()}
        elif act == "get_job_status":
            j = db.get_job(int(args.get("job_id") or 0))
            if not j:
                observation = {"error": "任务不存在"}; ok = False
            else:
                observation = {"id": j["id"], "name": j["name"], "status": j["status"], "done": j["done"],
                               "failed": j["failed"], "total": j["total"],
                               "items": [{"idx": i["idx"], "status": i["status"], "seed": i["seed"]} for i in j.get("items", [])]}
        elif act == "create_project":
            try:
                p = db.create_project(str(args.get("name") or "Agent 项目"), str(args.get("description") or ""), user.get("id"))
                observation = {"project": {"id": p["id"], "name": p["name"]}}
            except Exception as exc:
                observation = {"error": str(exc)}; ok = False
        elif act == "add_knowledge":
            try:
                d = rag.add_document(str(args.get("name") or ""), str(args.get("content") or ""), "agent", user.get("id"))
                observation = {"doc": d}
            except Exception as exc:
                observation = {"error": str(exc)}; ok = False
        elif act in ("create_job", "cancel_job", "retry_job"):
            if not allow_execute:
                observation = {"error": "当前是只读/草稿模式，未授予直接执行权限；请使用 propose_job"}
                ok = False
            elif act == "create_job":
                try:
                    draft = _normalize_draft(args, goal, project_id)
                    observation = _create_real_job(draft, user)
                except Exception as exc:
                    observation = {"error": str(exc)}; ok = False
            elif act == "cancel_job":
                jid = int(args.get("job_id") or 0)
                observation = {"job_id": jid, "canceled": jobs.cancel_job(jid, user)}
                if not observation["canceled"]:
                    observation["error"] = "任务不存在或不在排队/运行中"; ok = False
            else:
                jid = int(args.get("job_id") or 0)
                observation = {"job_id": jid, "retried": jobs.retry_job(jid, user)}
                if not observation["retried"]:
                    observation["error"] = "任务不存在或没有可重试项"; ok = False
        elif act == "finish":
            final = str(args.get("answer") or thought or "完成")
            trace.append({"step": step + 1, "thought": thought, "action": "finish", "args": args, "ok": True})
            messages.append({"role": "assistant", "content": reply})
            status = "completed"
            break
        else:
            observation = {"error": "未知工具：" + act}
            ok = False
        trace.append({"step": step + 1, "thought": thought, "action": act, "args": args,
                      "ok": ok, "observation": observation})
        messages.append({"role": "assistant", "content": reply})
        messages.append({"role": "user", "content": "Observation: " + _clip(json.dumps(observation, ensure_ascii=False), 3500)})
    if not final and status != "completed":
        final = "Agent 已达到最大步数；请查看步骤记录或缩小目标后重试。"
    run_id = db.create_agent_run(goal, project_id, status, trace, draft, final, user.get("id"))
    return db.get_agent_run(run_id) or {"id": run_id, "status": status, "trace": trace, "draft": draft, "final_text": final}
