# -*- coding: utf-8 -*-
"""Anime Studio WebUI - FastAPI control plane for a local ComfyUI studio."""
import io
import json
import base64
import re
import shutil
import zipfile
from pathlib import Path
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import agent, ai, auth, character_analysis, comfy, config, db, jobs, rag, vector_store

APP_VERSION = "1.6.1"

app = FastAPI(title="Anime Studio WebUI", version=APP_VERSION, docs_url="/api/docs", redoc_url=None)
runner = jobs.JobRunner()
db.init_db()
rag.ensure_seed_documents()
runner.start()


class SetupIn(BaseModel):
    username: str = Field(min_length=2, max_length=32)
    password: str = Field(min_length=6, max_length=128)


class LoginIn(BaseModel):
    username: str
    password: str


class UserIn(BaseModel):
    username: str = Field(min_length=2, max_length=32)
    password: str = Field(min_length=6, max_length=128)
    role: str = "artist"


class UserUpdateIn(BaseModel):
    role: Optional[str] = None
    active: Optional[bool] = None
    password: Optional[str] = Field(default=None, min_length=6, max_length=128)


class PasswordChangeIn(BaseModel):
    old_password: str
    new_password: str = Field(min_length=6, max_length=128)


class ProjectIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    description: str = ""


class JobIn(BaseModel):
    project_id: int
    name: str = "批量出图"
    prompts: List[str]
    model: str = "auto"
    width: int = Field(default=1216, ge=256, le=2048)
    height: int = Field(default=832, ge=256, le=2048)
    steps: int = Field(default=30, ge=1, le=80)
    cfg: float = Field(default=5.5, ge=0, le=20)
    sampler_name: str = "euler_ancestral"
    scheduler: str = "normal"
    hires_fix: bool = True
    hires_scale: float = Field(default=1.35, ge=1, le=2)
    hires_denoise: float = Field(default=0.4, ge=0.05, le=0.8)
    lora_name: str = "none"
    lora_strength: float = 0.8
    expand_prompt: bool = False
    expand_mode: Optional[str] = None
    seed_mode: str = "random"
    base_seed: int = 0
    seeds: Optional[List[int]] = None
    repeat: int = Field(default=1, ge=1, le=8)


class CharacterIn(BaseModel):
    name: str = Field(min_length=1, max_length=60)
    aliases: str = ""
    prompt: str = ""
    negative: str = ""
    lora: str = "none"
    lora_strength: float = 0.8
    base_family: str = ""


class CharacterUpdateIn(BaseModel):
    name: Optional[str] = None
    aliases: Optional[str] = None
    prompt: Optional[str] = None
    negative: Optional[str] = None
    lora: Optional[str] = None
    lora_strength: Optional[float] = None
    base_family: Optional[str] = None


class CharacterAnalyzeIn(BaseModel):
    lora_name: str
    save: bool = False
    overwrite: bool = False


class DatasetAnalyzeIn(BaseModel):
    dataset_id: int
    lora_name: str = ""
    save: bool = False
    overwrite: bool = False


class CharacterImportIn(BaseModel):
    cards: List[CharacterIn]
    overwrite: bool = False


class ReviewIn(BaseModel):
    status: str = "unreviewed"


class DatasetIn(BaseModel):
    name: str = Field(min_length=1, max_length=80)
    training_type: str = "character"
    subject: str = "我的角色"
    trigger_word: str = "ohwx subject"
    base_model: str = ""
    style_notes: str = ""


class DatasetUpdateIn(BaseModel):
    name: Optional[str] = None
    training_type: Optional[str] = None
    subject: Optional[str] = None
    trigger_word: Optional[str] = None
    base_model: Optional[str] = None
    style_notes: Optional[str] = None


class DatasetImageIn(BaseModel):
    filename: str
    image_base64: str


class CharacterImageIn(BaseModel):
    filename: str = "image.png"
    image_base64: str


class DatasetCaptionIn(BaseModel):
    caption: str = ""


class DatasetCaptionRunIn(BaseModel):
    provider: str = "wd14"
    style: str = "tags"
    overwrite: bool = False


class AISettingsIn(BaseModel):
    base_url: Optional[str] = None
    model: Optional[str] = None
    api_key: Optional[str] = None
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    clear_key: bool = False


class AIExpandIn(BaseModel):
    idea: str
    mode: str = "anime"
    language: str = "auto"
    extra: str = ""
    use_rag: bool = False


class AIBatchExpandIn(BaseModel):
    ideas: List[str]
    mode: str = "anime"
    language: str = "auto"
    extra: str = ""
    use_rag: bool = True


class AIChatIn(BaseModel):
    messages: List[Dict[str, str]]
    system: str = ""


class KnowledgeIn(BaseModel):
    name: str
    content: str
    source: str = "manual"


class KnowledgeSearchIn(BaseModel):
    query: str
    top_k: int = 4


class AgentRunIn(BaseModel):
    goal: str
    project_id: Optional[int] = None
    max_steps: int = 6
    allow_execute: bool = False


class TokenIn(BaseModel):
    name: str = Field(default="automation", max_length=80)


@app.exception_handler(ValueError)
async def value_error_handler(_request: Request, exc: ValueError):
    return JSONResponse(status_code=400, content={"detail": str(exc)})


def set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        auth.COOKIE_NAME, token, max_age=config.SESSION_DAYS * 86400,
        httponly=True, samesite="lax", secure=False, path="/",
    )


@app.get("/api/health")
def health():
    return {
        "ok": True,
        "version": APP_VERSION,
        "setup_required": db.user_count() == 0,
        "comfyui": comfy.health(),
    }


@app.post("/api/auth/setup")
def auth_setup(body: SetupIn, response: Response):
    if db.user_count() > 0:
        raise HTTPException(status_code=409, detail="已经完成初始化，请登录")
    user = db.create_user(body.username.strip(), auth.hash_password(body.password), "admin")
    token = auth.create_session(user["id"])
    set_session_cookie(response, token)
    with db.connect() as conn:
        db.audit(conn, user, "auth.setup", "user:%s" % user["username"])
        conn.commit()
    return {"ok": True, "user": user}


@app.post("/api/auth/login")
def auth_login(body: LoginIn, response: Response):
    row = db.get_user_by_name(body.username.strip())
    if not row or not row["active"] or not auth.verify_password(body.password, row["password_hash"]):
        raise HTTPException(status_code=401, detail="用户名或密码错误")
    token = auth.create_session(int(row["id"]))
    set_session_cookie(response, token)
    with db.connect() as conn:
        db.audit(conn, {"id": row["id"], "username": row["username"]}, "auth.login", "user:%s" % row["username"])
        conn.commit()
    return {"ok": True, "user": {"id": row["id"], "username": row["username"], "role": row["role"]}}


@app.post("/api/auth/logout")
def auth_logout(request: Request, response: Response):
    auth.delete_session(request.cookies.get(auth.COOKIE_NAME, ""))
    response.delete_cookie(auth.COOKIE_NAME, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
def auth_me(user=Depends(auth.current_user)):
    return {"user": user}


@app.post("/api/auth/password")
def auth_change_password(body: PasswordChangeIn, user=Depends(auth.current_user)):
    row = db.get_user(user["id"])
    if not row or not auth.verify_password(body.old_password, row["password_hash"]):
        raise HTTPException(status_code=400, detail="原密码不正确")
    db.update_user(user["id"], password_hash=auth.hash_password(body.new_password))
    with db.connect() as conn:
        db.audit(conn, user, "auth.password_change", "user:%s" % user["username"])
        conn.commit()
    return {"ok": True}


@app.get("/api/tokens")
def tokens_list(user=Depends(auth.require_admin)):
    return {"ok": True, "tokens": db.list_api_tokens()}


@app.post("/api/tokens")
def token_create(body: TokenIn, user=Depends(auth.require_admin)):
    token = db.create_api_token(body.name, user["id"])
    with db.connect() as conn:
        db.audit(conn, user, "token.create", "token:%s" % token["id"], token["name"])
        conn.commit()
    return {"ok": True, "token": token}


@app.delete("/api/tokens/{token_id}")
def token_revoke(token_id: int, user=Depends(auth.require_admin)):
    if not db.revoke_api_token(token_id):
        raise HTTPException(status_code=404, detail="Token 不存在")
    with db.connect() as conn:
        db.audit(conn, user, "token.revoke", "token:%s" % token_id)
        conn.commit()
    return {"ok": True}


@app.get("/api/ai/settings")
def ai_settings(user=Depends(auth.current_user)):
    return {"ok": True, "settings": ai.public_settings()}


@app.put("/api/ai/settings")
def ai_settings_update(body: AISettingsIn, user=Depends(auth.require_admin)):
    try:
        settings = ai.save_config(body.model_dump(exclude_none=True))
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    with db.connect() as conn:
        db.audit(conn, user, "ai.settings_update", "ai", "model=%s has_key=%s" % (settings["model"], settings["has_key"]))
        conn.commit()
    return {"ok": True, "settings": settings}


@app.post("/api/ai/test")
def ai_test(user=Depends(auth.require_editor)):
    result = ai.test_connection()
    if result.get("ok"):
        return {"ok": True, **result}
    raise HTTPException(status_code=502, detail=result.get("error") or "AI 连接失败")


@app.post("/api/ai/expand")
def ai_expand(body: AIExpandIn, user=Depends(auth.require_editor)):
    try:
        result = ai.expand_prompt(body.idea, body.mode, body.language, body.extra, use_rag=body.use_rag)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    with db.connect() as conn:
        db.audit(conn, user, "ai.expand", "prompt", "mode=%s engine=%s" % (body.mode, result.get("engine")))
        conn.commit()
    return {"ok": True, **result}


@app.post("/api/ai/expand-batch")
def ai_expand_batch(body: AIBatchExpandIn, user=Depends(auth.require_editor)):
    results = ai.expand_batch(body.ideas, body.mode, body.language, body.extra, use_rag=body.use_rag)
    ok_count = sum(1 for r in results if r.get("ok"))
    with db.connect() as conn:
        db.audit(conn, user, "ai.expand_batch", "prompt", "count=%d ok=%d" % (len(results), ok_count))
        conn.commit()
    return {"ok": True, "results": results, "done": ok_count, "total": len(results)}


@app.post("/api/ai/chat")
def ai_chat(body: AIChatIn, user=Depends(auth.require_editor)):
    try:
        result = ai.chat(body.messages, body.system)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    return {"ok": True, **result}


@app.get("/api/knowledge")
def knowledge_list(user=Depends(auth.current_user)):
    return {"ok": True, "docs": db.list_knowledge_docs(), "mode": rag.vector_status().get("retrieval_mode"),
            "vector": rag.vector_status()}


@app.post("/api/knowledge")
def knowledge_add(body: KnowledgeIn, user=Depends(auth.require_editor)):
    try:
        doc = rag.add_document(body.name, body.content, body.source or "manual", user["id"])
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    with db.connect() as conn:
        db.audit(conn, user, "knowledge.add", "doc:%s" % doc["id"], doc["name"])
        conn.commit()
    return {"ok": True, "doc": doc}


@app.delete("/api/knowledge/{doc_id}")
def knowledge_delete(doc_id: int, user=Depends(auth.require_editor)):
    if not rag.delete_document(doc_id):
        raise HTTPException(status_code=404, detail="文档不存在")
    with db.connect() as conn:
        db.audit(conn, user, "knowledge.delete", "doc:%s" % doc_id)
        conn.commit()
    return {"ok": True}


@app.post("/api/knowledge/search")
def knowledge_search(body: KnowledgeSearchIn, user=Depends(auth.current_user)):
    return {"ok": True, **rag.retrieve(body.query, body.top_k)}


@app.get("/api/knowledge/evaluate")
def knowledge_evaluate(top_k: int = 3, user=Depends(auth.current_user)):
    return {"ok": True, **rag.evaluate(top_k)}


@app.post("/api/knowledge/reindex")
def knowledge_reindex(user=Depends(auth.require_editor)):
    try:
        result = vector_store.reindex()
    except Exception as exc:
        raise HTTPException(status_code=502, detail="重建向量索引失败: " + str(exc))
    with db.connect() as conn:
        db.audit(conn, user, "knowledge.reindex", "vector", "count=%s" % result.get("count"))
        conn.commit()
    return {"ok": True, **result, "vector": rag.vector_status()}


@app.post("/api/agent/run")
def agent_run(body: AgentRunIn, user=Depends(auth.require_editor)):
    try:
        run = agent.run(body.goal, body.project_id, user, max_steps=body.max_steps, allow_execute=body.allow_execute)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    except RuntimeError as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    with db.connect() as conn:
        db.audit(conn, user, "agent.run", "agent:%s" % run["id"], run.get("status", ""))
        conn.commit()
    if any(t.get("action") in ("create_job", "retry_job") for t in run.get("trace", [])):
        runner.wake()
    return {"ok": True, "run": run}


@app.get("/api/agent/runs")
def agent_runs(user=Depends(auth.current_user)):
    return {"ok": True, "runs": db.list_agent_runs()}


@app.get("/api/agent/runs/{run_id}")
def agent_run_get(run_id: int, user=Depends(auth.current_user)):
    run = db.get_agent_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Agent 运行记录不存在")
    return {"ok": True, "run": run}


@app.delete("/api/agent/runs/{run_id}")
def agent_run_delete(run_id: int, user=Depends(auth.require_editor)):
    if not db.delete_agent_run(run_id):
        raise HTTPException(status_code=404, detail="Agent 运行记录不存在")
    with db.connect() as conn:
        db.audit(conn, user, "agent.delete", "agent:%s" % run_id)
        conn.commit()
    return {"ok": True}


@app.post("/api/agent/runs/{run_id}/enqueue")
def agent_run_enqueue(run_id: int, user=Depends(auth.require_editor)):
    run = db.get_agent_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Agent 运行记录不存在")
    if run.get("status") == "enqueued":
        raise HTTPException(status_code=409, detail="该 Agent 草稿已经提交过任务")
    draft = run.get("draft") or {}
    prompts = draft.get("prompts") or []
    if not prompts:
        raise HTTPException(status_code=400, detail="Agent 没有生成任务草稿")
    project_id = draft.get("project_id") or run.get("project_id")
    try:
        project_id = int(project_id)
    except Exception:
        raise HTTPException(status_code=400, detail="草稿缺少项目 ID")
    with db.connect() as conn:
        p = conn.execute("SELECT id FROM projects WHERE id=?", (project_id,)).fetchone()
    if not p:
        raise HTTPException(status_code=400, detail="项目不存在")
    try:
        models = comfy.get_checkpoints()
    except Exception as exc:
        raise HTTPException(status_code=502, detail="无法读取 ComfyUI 模型列表: " + str(exc))
    names = [m["name"] for m in models]
    params = draft.get("params") or {}
    requested = params.get("model") or "auto"
    if requested == "auto":
        resolved = comfy.auto_checkpoint(models)
        if not resolved:
            raise HTTPException(status_code=400, detail="本机没有可用底模")
    else:
        resolved = requested
        if names and resolved not in names:
            raise HTTPException(status_code=400, detail="所选底模未在本机检测到")
    fam = next((m["family"] for m in models if m["name"] == resolved), "Unknown")
    character = db.match_character("\n".join(prompts))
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
        "from_agent_run": run_id,
    }
    try:
        job_id = jobs.create_job(project_id, draft.get("name") or "Agent 方案", prompts, payload, user)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    db.update_agent_run(run_id, status="enqueued")
    with db.connect() as conn:
        db.audit(conn, user, "agent.enqueue", "agent:%s/job:%s" % (run_id, job_id))
        conn.commit()
    runner.wake()
    return {"ok": True, "job_id": job_id}


@app.get("/api/projects")
def projects(user=Depends(auth.current_user)):
    return {"projects": db.list_projects()}


@app.post("/api/projects")
def project_create(body: ProjectIn, user=Depends(auth.require_editor)):
    try:
        p = db.create_project(body.name, body.description, user["id"])
    except Exception as exc:
        raise HTTPException(status_code=400, detail="项目名已存在或无效: " + str(exc))
    with db.connect() as conn:
        db.audit(conn, user, "project.create", "project:%s" % p["id"], p["name"])
        conn.commit()
    return {"ok": True, "project": p}


@app.put("/api/projects/{project_id}")
def project_update(project_id: int, body: ProjectIn, user=Depends(auth.require_editor)):
    with db.connect() as conn:
        cur = conn.execute("UPDATE projects SET name=?, description=? WHERE id=?", (body.name.strip(), body.description or "", project_id))
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="项目不存在")
        db.audit(conn, user, "project.update", "project:%s" % project_id, body.name.strip())
        conn.commit()
    return {"ok": True}


@app.delete("/api/projects/{project_id}")
def project_delete(project_id: int, user=Depends(auth.require_editor)):
    with db.connect() as conn:
        p = conn.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
        if not p:
            raise HTTPException(status_code=404, detail="项目不存在")
        jobs_count = int(conn.execute("SELECT COUNT(*) FROM jobs WHERE project_id=?", (project_id,)).fetchone()[0])
        total = int(conn.execute("SELECT COUNT(*) FROM projects").fetchone()[0])
    if jobs_count:
        raise HTTPException(status_code=409, detail="项目下还有 %d 个任务，请先删除任务" % jobs_count)
    if total <= 1:
        raise HTTPException(status_code=409, detail="至少保留一个项目")
    db.delete_project(project_id)
    with db.connect() as conn:
        db.audit(conn, user, "project.delete", "project:%s" % project_id, p["name"])
        conn.commit()
    return {"ok": True}


@app.get("/api/models")
def models(user=Depends(auth.current_user)):
    try:
        items = comfy.get_checkpoints()
    except Exception as exc:
        raise HTTPException(status_code=502, detail="无法读取 ComfyUI 模型列表: " + str(exc))
    opts = comfy.get_sampler_options()
    return {
        "models": items, "auto": comfy.auto_checkpoint(items), "loras": comfy.get_loras(),
        "samplers": opts.get("samplers", []), "schedulers": opts.get("schedulers", []),
        "anima": comfy.get_anima_assets(),
    }


@app.get("/api/runtime/selfcheck")
def runtime_selfcheck(user=Depends(auth.current_user)):
    return comfy.runtime_selfcheck()


@app.post("/api/models/import")
async def model_import(request: Request, kind: str = "lora", filename: str = "", user=Depends(auth.require_editor)):
    """Receive a model file chosen in the browser's file explorer and store it in ComfyUI's model folder."""
    if kind not in ("checkpoint", "lora"):
        raise HTTPException(status_code=400, detail="kind 只能是 checkpoint 或 lora")
    if not config.COMFYUI_ROOT:
        raise HTTPException(status_code=400, detail="未检测到本机 ComfyUI 目录，无法导入模型；请设置 COMFYUI_ROOT 后重启")
    safe = re.sub(r"[^A-Za-z0-9._\-\u4e00-\u9fff]+", "_", Path(filename or "model.safetensors").name).strip("._")
    if not safe:
        safe = "model.safetensors"
    ext = Path(safe).suffix.lower()
    if ext not in (".safetensors", ".ckpt", ".pt", ".pth", ".bin"):
        raise HTTPException(status_code=400, detail="只支持 .safetensors / .ckpt / .pt / .pth / .bin 模型文件")
    sub = "checkpoints" if kind == "checkpoint" else "loras"
    target_dir = (config.COMFYUI_ROOT / "models" / sub).resolve()
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / safe
    n = 2
    while target.exists():
        target = target_dir / ("%s_%d%s" % (Path(safe).stem, n, ext))
        n += 1
    tmp = target.with_suffix(target.suffix + ".part")
    total = 0
    try:
        with open(tmp, "wb") as fh:
            async for chunk in request.stream():
                if not chunk:
                    continue
                total += len(chunk)
                if total > 30 * 1024 * 1024 * 1024:
                    raise HTTPException(status_code=413, detail="模型文件超过 30GB 限制")
                fh.write(chunk)
        if total == 0:
            raise HTTPException(status_code=400, detail="上传文件为空")
        tmp.replace(target)
    except HTTPException:
        try: tmp.unlink(missing_ok=True)
        except Exception: pass
        raise
    except Exception as exc:
        try: tmp.unlink(missing_ok=True)
        except Exception: pass
        raise HTTPException(status_code=500, detail="保存模型失败: " + str(exc))
    with db.connect() as conn:
        db.audit(conn, user, "model.import", "%s:%s" % (kind, target.name), "bytes=%d" % total)
        conn.commit()
    return {"ok": True, "name": target.name, "kind": kind, "bytes": total, "dir": str(target_dir)}


@app.post("/api/models/open-folder")
def models_open_folder(kind: str = "lora", user=Depends(auth.require_editor)):
    if not config.COMFYUI_ROOT:
        raise HTTPException(status_code=400, detail="未检测到 ComfyUI 目录")
    sub = "loras" if kind == "lora" else "checkpoints"
    folder = (config.COMFYUI_ROOT / "models" / sub).resolve()
    folder.mkdir(parents=True, exist_ok=True)
    try:
        result = comfy.open_folder("lora" if kind == "lora" else "dataset", str(folder))
    except Exception as exc:
        raise HTTPException(status_code=502, detail="打开文件夹失败: " + str(exc))
    if result.get("ok") is False:
        raise HTTPException(status_code=502, detail=result.get("error") or "打开文件夹失败")
    return {"ok": True, "path": str(folder)}


@app.get("/api/characters")
def characters(user=Depends(auth.current_user)):
    with db.connect() as conn:
        rows = conn.execute("SELECT * FROM character_cards ORDER BY id").fetchall()
    out = []
    for r in rows:
        card = dict(r)
        imgs = db.list_character_images(card["id"])
        card["images"] = [{
            "id": im["id"], "filename": im["filename"],
            "url": "/api/characters/%d/images/%d/file" % (card["id"], im["id"]),
        } for im in imgs]
        card["cover_url"] = card["images"][0]["url"] if card["images"] else ""
        out.append(card)
    return {"characters": out}


@app.get("/api/characters/{card_id}")
def character_get(card_id: int, user=Depends(auth.current_user)):
    card = db.get_character(card_id)
    if not card:
        raise HTTPException(status_code=404, detail="角色卡不存在")
    imgs = db.list_character_images(card_id)
    card["images"] = [{
        "id": im["id"], "filename": im["filename"],
        "url": "/api/characters/%d/images/%d/file" % (card_id, im["id"]),
    } for im in imgs]
    card["cover_url"] = card["images"][0]["url"] if card["images"] else ""
    return {"ok": True, "character": card}


def _character_root(card_id: int) -> Path:
    return config.DATA_DIR / "characters" / ("card_%d" % card_id)


@app.post("/api/characters/{card_id}/images")
def character_image_upload(card_id: int, body: CharacterImageIn, user=Depends(auth.require_admin)):
    card = db.get_character(card_id)
    if not card:
        raise HTTPException(status_code=404, detail="角色卡不存在")
    raw = body.image_base64.strip()
    if raw.startswith("data:"):
        raw = raw.split(",", 1)[-1]
    try:
        data = base64.b64decode(raw)
    except Exception:
        raise HTTPException(status_code=400, detail="image_base64 无法解码")
    if not data or len(data) > 30 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="图片为空或超过 30MB")
    root = _character_root(card_id)
    root.mkdir(parents=True, exist_ok=True)
    filename = _safe_image_filename(body.filename)
    target = root / filename
    n = 2
    while target.exists():
        target = root / ("%s_%d%s" % (Path(filename).stem, n, Path(filename).suffix))
        n += 1
    target.write_bytes(data)
    img = db.add_character_image(card_id, target.name)
    with db.connect() as conn:
        db.audit(conn, user, "character.image_upload", "character:%s" % card_id, target.name)
        conn.commit()
    return {"ok": True, "image": {
        "id": img["id"], "filename": target.name,
        "url": "/api/characters/%d/images/%d/file" % (card_id, img["id"]),
    }}


@app.get("/api/characters/{card_id}/images/{image_id}/file")
def character_image_file(card_id: int, image_id: int, user=Depends(auth.current_user)):
    img = db.get_character_image(image_id)
    if not img or int(img["card_id"]) != int(card_id):
        raise HTTPException(status_code=404, detail="图片不存在")
    path = _character_root(card_id) / img["filename"]
    if not path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(str(path))


@app.delete("/api/characters/{card_id}/images/{image_id}")
def character_image_delete(card_id: int, image_id: int, user=Depends(auth.require_admin)):
    img = db.get_character_image(image_id)
    if not img or int(img["card_id"]) != int(card_id):
        raise HTTPException(status_code=404, detail="图片不存在")
    db.delete_character_image(image_id)
    try:
        (_character_root(card_id) / img["filename"]).unlink(missing_ok=True)
    except Exception:
        pass
    with db.connect() as conn:
        db.audit(conn, user, "character.image_delete", "character:%s" % card_id, img["filename"])
        conn.commit()
    return {"ok": True}


def _save_character_cards(cards: List[Dict[str, Any]], overwrite: bool, user: Dict[str, Any], action: str) -> Dict[str, int]:
    counts = {"created": 0, "updated": 0, "skipped": 0}
    for card in cards:
        try:
            result = db.upsert_character(card, overwrite=overwrite)
            counts[result] = counts.get(result, 0) + 1
        except Exception:
            counts["skipped"] += 1
    with db.connect() as conn:
        db.audit(conn, user, action, "characters", "created=%d updated=%d skipped=%d" % (
            counts["created"], counts["updated"], counts["skipped"]))
        conn.commit()
    return counts


@app.post("/api/characters/analyze-lora")
def character_analyze_lora(body: CharacterAnalyzeIn, user=Depends(auth.require_admin)):
    try:
        result = character_analysis.analyze_lora(body.lora_name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if body.save:
        result["saved"] = _save_character_cards(result.get("candidates") or [], body.overwrite, user, "character.analyze_lora")
    return result


@app.post("/api/characters/analyze-dataset")
def character_analyze_dataset(body: DatasetAnalyzeIn, user=Depends(auth.require_admin)):
    try:
        result = character_analysis.analyze_dataset(body.dataset_id, body.lora_name)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    if body.save and result.get("candidate"):
        result["saved"] = _save_character_cards([result["candidate"]], body.overwrite, user, "character.analyze_dataset")
    return result


@app.post("/api/characters/import")
def character_import(body: CharacterImportIn, user=Depends(auth.require_admin)):
    cards = [c.model_dump() for c in body.cards]
    counts = _save_character_cards(cards, body.overwrite, user, "character.import")
    return {"ok": True, "saved": counts}


@app.post("/api/characters")
def character_create(body: CharacterIn, user=Depends(auth.require_admin)):
    try:
        with db.connect() as conn:
            cur = conn.execute(
                "INSERT INTO character_cards(name, aliases, prompt, negative, lora, lora_strength, base_family, created_at)"
                " VALUES(?,?,?,?,?,?,?,?)",
                (body.name.strip(), body.aliases, body.prompt, body.negative, body.lora, body.lora_strength, body.base_family, db.now_iso()),
            )
            db.audit(conn, user, "character.create", "character:%s" % body.name, body.lora)
            conn.commit()
            card = dict(conn.execute("SELECT * FROM character_cards WHERE id=?", (cur.lastrowid,)).fetchone())
    except Exception as exc:
        raise HTTPException(status_code=400, detail="角色创建失败（名称可能已存在）: " + str(exc))
    return {"ok": True, "character": card}


@app.put("/api/characters/{card_id}")
def character_update(card_id: int, body: CharacterUpdateIn, user=Depends(auth.require_admin)):
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    card = db.update_character(card_id, fields)
    if not card:
        raise HTTPException(status_code=404, detail="角色卡不存在")
    with db.connect() as conn:
        db.audit(conn, user, "character.update", "character:%s" % card["name"])
        conn.commit()
    return {"ok": True, "character": card}


@app.delete("/api/characters/{card_id}")
def character_delete(card_id: int, user=Depends(auth.require_admin)):
    if not db.delete_character(card_id):
        raise HTTPException(status_code=404, detail="角色卡不存在")
    shutil.rmtree(_character_root(card_id), ignore_errors=True)
    with db.connect() as conn:
        db.audit(conn, user, "character.delete", "character:%s" % card_id)
        conn.commit()
    return {"ok": True}


@app.post("/api/characters/sync")
def character_sync(user=Depends(auth.require_admin)):
    count = db.sync_characters_from_plugin()
    with db.connect() as conn:
        db.audit(conn, user, "character.sync", "plugin", "inserted=%d" % count)
        conn.commit()
    return {"ok": True, "inserted": count}


@app.get("/api/dashboard")
def dashboard(user=Depends(auth.current_user)):
    return db.get_dashboard()


@app.get("/api/jobs")
def job_list(project_id: Optional[int] = None, limit: int = 100, user=Depends(auth.current_user)):
    return {"jobs": db.list_jobs(limit=min(max(limit, 1), 200), project_id=project_id)}


@app.post("/api/jobs")
def job_create(body: JobIn, user=Depends(auth.require_editor)):
    try:
        models = comfy.get_checkpoints()
    except Exception as exc:
        raise HTTPException(status_code=502, detail="无法读取 ComfyUI 模型列表: " + str(exc))
    names = [m["name"] for m in models]
    requested = body.model or "auto"
    if requested == "auto":
        resolved = comfy.auto_checkpoint(models)
        if not resolved:
            raise HTTPException(status_code=400, detail="本机没有可用底模，请先放入 ComfyUI/models/checkpoints")
    else:
        resolved = requested
    fam = next((m["family"] for m in models if m["name"] == resolved), "Unknown")
    character = db.match_character("\n".join(body.prompts))
    character_name = character["name"] if character else ""
    loras = comfy.get_loras()
    lora_name = body.lora_name or "none"
    lora_strength = float(body.lora_strength)
    lora_source = "manual" if lora_name not in ("none", "") else "none"
    if lora_name in ("none", "") and character and character.get("lora") not in ("none", "", None) and character["lora"] in loras:
        lora_name = character["lora"]
        lora_strength = float(character.get("lora_strength", 0.8))
        lora_source = "character-card"
    expand_mode = body.expand_mode if body.expand_mode is not None else ("plugin" if body.expand_prompt else "none")
    if expand_mode not in ("none", "plugin", "ai"):
        raise HTTPException(status_code=400, detail="expand_mode 只能是 none / plugin / ai")
    if expand_mode == "ai" and not ai.is_configured():
        raise HTTPException(status_code=400, detail="AI 扩写未配置：请管理员先到「AI 提示词」设置 Base URL、API Key 和模型")
    params = {
        "model": resolved,
        "model_requested": requested,
        "model_family": fam,
        "character_name": character_name,
        "lora_name": lora_name,
        "lora_strength": lora_strength,
        "lora_source": lora_source,
        "width": body.width, "height": body.height, "steps": body.steps, "cfg": body.cfg,
        "sampler_name": body.sampler_name, "scheduler": body.scheduler,
        "hires_fix": body.hires_fix, "hires_scale": body.hires_scale, "hires_denoise": body.hires_denoise,
        "lora_name": lora_name, "lora_strength": lora_strength,
        "expand_prompt": expand_mode != "none", "expand_mode": expand_mode,
        "seed_mode": body.seed_mode, "base_seed": body.base_seed,
        "repeat": body.repeat,
    }
    try:
        job_id = jobs.create_job(body.project_id, body.name, body.prompts, params, user, seeds=body.seeds, repeat=body.repeat)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
    runner.wake()
    return {"ok": True, "job_id": job_id}


@app.get("/api/jobs/{job_id}")
def job_get(job_id: int, user=Depends(auth.current_user)):
    job = db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="任务不存在")
    for it in job.get("items") or []:
        if it.get("image_path") and it.get("status") == "done":
            it["image_url"] = "/api/items/%d/image" % it["id"]
    return {"job": job}


@app.post("/api/jobs/{job_id}/cancel")
def job_cancel(job_id: int, user=Depends(auth.require_editor)):
    return {"ok": jobs.cancel_job(job_id, user)}


@app.post("/api/jobs/{job_id}/retry")
def job_retry(job_id: int, user=Depends(auth.require_editor)):
    ok = jobs.retry_job(job_id, user)
    if ok:
        runner.wake()
    return {"ok": ok}


@app.post("/api/jobs/{job_id}/items/{idx}/retry")
def job_item_retry(job_id: int, idx: int, user=Depends(auth.require_editor)):
    ok = jobs.retry_item(job_id, idx, user)
    if ok:
        runner.wake()
    return {"ok": ok}


@app.delete("/api/jobs/{job_id}")
def job_delete(job_id: int, user=Depends(auth.require_editor)):
    job = db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="任务不存在")
    if job["status"] in ("queued", "running"):
        jobs.cancel_job(job_id, user)
    for item in job.get("items") or []:
        if item.get("image_path"):
            path = config.DATA_DIR / item["image_path"]
            try:
                if path.is_file():
                    path.unlink()
                meta = path.with_suffix(".json")
                if meta.is_file():
                    meta.unlink()
            except OSError:
                pass
    out_dir = config.DATA_DIR / "outputs" / ("job_%d" % job_id)
    if out_dir.is_dir():
        shutil.rmtree(out_dir, ignore_errors=True)
    db.delete_job(job_id)
    with db.connect() as conn:
        db.audit(conn, user, "job.delete", "job:%s" % job_id, job["name"])
        conn.commit()
    return {"ok": True}


@app.get("/api/jobs/{job_id}/export")
def job_export(job_id: int, user=Depends(auth.current_user)):
    job = db.get_job(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="任务不存在")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        meta = {"job": {k: v for k, v in job.items() if k != "items"}, "items": []}
        for item in job.get("items") or []:
            item_meta = {
                "idx": item["idx"], "prompt": item["prompt"], "seed": item["seed"],
                "status": item["status"], "error": item["error"],
                "image_path": item["image_path"],
            }
            try:
                if item.get("meta_json"):
                    item_meta["meta"] = json.loads(item["meta_json"])
            except Exception:
                pass
            meta["items"].append(item_meta)
            if item.get("image_path"):
                p = (config.DATA_DIR / item["image_path"]).resolve()
                if str(p).startswith(str(config.DATA_DIR.resolve())) and p.is_file():
                    zf.write(p, "images/item_%03d.png" % item["idx"])
        zf.writestr("metadata.json", json.dumps(meta, ensure_ascii=False, indent=2))
        zf.writestr("prompts.txt", "\n".join(i["prompt"] for i in job.get("items") or []))
    buf.seek(0)
    with db.connect() as conn:
        db.audit(conn, user, "job.export", "job:%s" % job_id)
        conn.commit()
    return StreamingResponse(buf, media_type="application/zip", headers={"Content-Disposition": 'attachment; filename="job_%d.zip"' % job_id})


@app.get("/api/gallery")
def gallery(limit: int = 120, project_id: Optional[int] = None, review_status: Optional[str] = None, user=Depends(auth.current_user)):
    limit = min(max(limit, 1), 300)
    with db.connect() as conn:
        if project_id and review_status:
            rows = conn.execute(
                "SELECT i.*, j.name AS job_name, j.project_id, p.name AS project_name FROM job_items i"
                " JOIN jobs j ON j.id=i.job_id JOIN projects p ON p.id=j.project_id"
                " WHERE i.status='done' AND j.project_id=? AND i.review_status=? ORDER BY i.id DESC LIMIT ?",
                (project_id, review_status, limit),
            ).fetchall()
        elif review_status:
            rows = conn.execute(
                "SELECT i.*, j.name AS job_name, j.project_id, p.name AS project_name FROM job_items i"
                " JOIN jobs j ON j.id=i.job_id JOIN projects p ON p.id=j.project_id"
                " WHERE i.status='done' AND i.review_status=? ORDER BY i.id DESC LIMIT ?",
                (review_status, limit),
            ).fetchall()
        elif project_id:
            rows = conn.execute(
                "SELECT i.*, j.name AS job_name, j.project_id, p.name AS project_name FROM job_items i"
                " JOIN jobs j ON j.id=i.job_id JOIN projects p ON p.id=j.project_id"
                " WHERE i.status='done' AND j.project_id=? ORDER BY i.id DESC LIMIT ?",
                (project_id, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT i.*, j.name AS job_name, j.project_id, p.name AS project_name FROM job_items i"
                " JOIN jobs j ON j.id=i.job_id JOIN projects p ON p.id=j.project_id"
                " WHERE i.status='done' ORDER BY i.id DESC LIMIT ?",
                (limit,),
            ).fetchall()
    out = []
    for r in rows:
        d = dict(r)
        try:
            d["meta"] = json.loads(d.get("meta_json") or "{}")
        except Exception:
            d["meta"] = {}
        d["image_url"] = "/api/items/%d/image" % d["id"]
        d.pop("meta_json", None)
        out.append(d)
    return {"items": out}


@app.post("/api/items/{item_id}/review")
def item_review(item_id: int, body: ReviewIn, user=Depends(auth.require_editor)):
    if body.status not in ("unreviewed", "approved", "rejected"):
        raise HTTPException(status_code=400, detail="review_status 只能是 unreviewed / approved / rejected")
    item = db.set_review_status(item_id, body.status)
    if not item:
        raise HTTPException(status_code=404, detail="图片项不存在")
    with db.connect() as conn:
        db.audit(conn, user, "item.review", "item:%s" % item_id, body.status)
        conn.commit()
    return {"ok": True, "item_id": item_id, "review_status": body.status}


@app.delete("/api/items/{item_id}")
def item_delete(item_id: int, user=Depends(auth.require_editor)):
    with db.connect() as conn:
        row = conn.execute("SELECT * FROM job_items WHERE id=?", (item_id,)).fetchone()
    if not row:
        raise HTTPException(status_code=404, detail="图片项不存在")
    if row["image_path"]:
        path = config.DATA_DIR / row["image_path"]
        try:
            if path.is_file():
                path.unlink()
            meta = path.with_suffix(".json")
            if meta.is_file():
                meta.unlink()
        except OSError:
            pass
    db.mark_item_deleted(item_id)
    with db.connect() as conn:
        db.audit(conn, user, "item.delete", "item:%s" % item_id)
        conn.commit()
    return {"ok": True}


@app.get("/api/items/{item_id}/image")
def item_image(item_id: int, user=Depends(auth.current_user)):
    with db.connect() as conn:
        row = conn.execute("SELECT image_path FROM job_items WHERE id=?", (item_id,)).fetchone()
    if not row or not row["image_path"]:
        raise HTTPException(status_code=404, detail="图片不存在")
    p = (config.DATA_DIR / row["image_path"]).resolve()
    if not str(p).startswith(str(config.DATA_DIR.resolve())) or not p.is_file():
        raise HTTPException(status_code=404, detail="图片不存在")
    return FileResponse(str(p), media_type="image/png")


def _dataset_root(dataset_id: int) -> Path:
    p = config.DATA_DIR / "datasets" / ("ds_%d" % dataset_id)
    (p / "images").mkdir(parents=True, exist_ok=True)
    return p


def _safe_image_filename(name: str) -> str:
    name = Path(name or "image.png").name
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(name).stem).strip("._") or "image"
    ext = Path(name).suffix.lower()
    if ext not in (".png", ".jpg", ".jpeg", ".webp"):
        ext = ".png"
    return stem[:80] + ext


def _write_caption(dataset_id: int, image: Dict[str, Any]) -> None:
    stem = Path(image["filename"]).stem
    path = _dataset_root(dataset_id) / "images" / (stem + ".txt")
    path.write_text(str(image.get("caption") or ""), encoding="utf-8")


def _dataset_payload(ds: Dict[str, Any], include_dir: bool = True) -> Dict[str, Any]:
    images = [{
        "id": i["id"], "filename": i["filename"], "caption": i["caption"],
        "caption_source": i["caption_source"], "created_at": i["created_at"],
        "url": "/api/datasets/%d/images/%d/file" % (ds["id"], i["id"]),
    } for i in (ds.get("images") or [])]
    out = dict(ds)
    out["images"] = images
    out["image_count"] = len(images)
    out["caption_count"] = sum(1 for i in images if i["caption"])
    if include_dir:
        out["images_dir"] = str(_dataset_root(ds["id"]) / "images")
    return out


def _append_trigger(caption: str, trigger: str) -> str:
    caption = (caption or "").strip()
    trigger = (trigger or "").strip()
    if trigger and not caption.lower().startswith(trigger.lower()):
        return (trigger + ", " + caption).strip(", ")
    return caption


@app.get("/api/datasets")
def datasets_list(user=Depends(auth.current_user)):
    rows = db.list_datasets()
    for d in rows:
        full = db.get_dataset(d["id"]) or {}
        imgs = full.get("images") or []
        d["cover_url"] = ("/api/datasets/%d/images/%d/file" % (d["id"], imgs[0]["id"])) if imgs else ""
    return {"datasets": rows}


@app.post("/api/datasets")
def dataset_create(body: DatasetIn, user=Depends(auth.require_editor)):
    if body.training_type not in ("character", "style", "object"):
        raise HTTPException(status_code=400, detail="training_type 只能是 character / style / object")
    ds = db.create_dataset(body.name, body.training_type, body.subject, body.trigger_word, body.base_model, body.style_notes, user["id"])
    _dataset_root(ds["id"])
    with db.connect() as conn:
        db.audit(conn, user, "dataset.create", "dataset:%s" % ds["id"], ds["name"])
        conn.commit()
    return {"ok": True, "dataset": _dataset_payload(ds, include_dir=False)}


@app.get("/api/datasets/{dataset_id}")
def dataset_get(dataset_id: int, user=Depends(auth.current_user)):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    return {"dataset": _dataset_payload(ds)}


@app.put("/api/datasets/{dataset_id}")
def dataset_update(dataset_id: int, body: DatasetUpdateIn, user=Depends(auth.require_editor)):
    fields = {k: v for k, v in body.model_dump().items() if v is not None}
    if fields.get("training_type") and fields["training_type"] not in ("character", "style", "object"):
        raise HTTPException(status_code=400, detail="training_type 只能是 character / style / object")
    if not db.update_dataset_fields(dataset_id, fields):
        raise HTTPException(status_code=404, detail="数据集不存在")
    with db.connect() as conn:
        db.audit(conn, user, "dataset.update", "dataset:%s" % dataset_id)
        conn.commit()
    return {"ok": True, "dataset": _dataset_payload(db.get_dataset(dataset_id))}


@app.post("/api/datasets/{dataset_id}/images")
def dataset_image_upload(dataset_id: int, body: DatasetImageIn, user=Depends(auth.require_editor)):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    raw = body.image_base64.strip()
    if raw.startswith("data:"):
        raw = raw.split(",", 1)[-1]
    try:
        data = base64.b64decode(raw)
    except Exception:
        raise HTTPException(status_code=400, detail="image_base64 无法解码")
    if not data or len(data) > 30 * 1024 * 1024:
        raise HTTPException(status_code=400, detail="图片为空或超过 30MB")
    filename = _safe_image_filename(body.filename)
    root = _dataset_root(dataset_id) / "images"
    target = root / filename
    n = 2
    while target.exists():
        target = root / ("%s_%d%s" % (Path(filename).stem, n, Path(filename).suffix))
        n += 1
    target.write_bytes(data)
    img = db.add_dataset_image(dataset_id, target.name)
    db.update_dataset_image(img["id"], "", "")
    with db.connect() as conn:
        db.audit(conn, user, "dataset.image_upload", "dataset:%s" % dataset_id, target.name)
        conn.commit()
    return {"ok": True, "image": {"id": img["id"], "filename": target.name, "url": "/api/datasets/%d/images/%d/file" % (dataset_id, img["id"])}}


@app.delete("/api/datasets/{dataset_id}/images/{image_id}")
def dataset_image_delete(dataset_id: int, image_id: int, user=Depends(auth.require_editor)):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    img = next((i for i in ds["images"] if i["id"] == image_id), None)
    if not img:
        raise HTTPException(status_code=404, detail="图片不存在")
    root = _dataset_root(dataset_id) / "images"
    for p in (root / img["filename"], root / (Path(img["filename"]).stem + ".txt")):
        try:
            if p.is_file():
                p.unlink()
        except OSError:
            pass
    db.delete_dataset_image(image_id)
    with db.connect() as conn:
        db.audit(conn, user, "dataset.image_delete", "dataset:%s/image:%s" % (dataset_id, image_id), img["filename"])
        conn.commit()
    return {"ok": True}


@app.delete("/api/datasets/{dataset_id}")
def dataset_delete(dataset_id: int, user=Depends(auth.require_editor)):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    root = config.DATA_DIR / "datasets" / ("ds_%d" % dataset_id)
    if root.is_dir():
        shutil.rmtree(root, ignore_errors=True)
    db.delete_dataset(dataset_id)
    with db.connect() as conn:
        db.audit(conn, user, "dataset.delete", "dataset:%s" % dataset_id, ds["name"])
        conn.commit()
    return {"ok": True}


@app.get("/api/datasets/{dataset_id}/images/{image_id}/file")
def dataset_image_file(dataset_id: int, image_id: int, user=Depends(auth.current_user)):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    img = next((i for i in ds["images"] if i["id"] == image_id), None)
    if not img:
        raise HTTPException(status_code=404, detail="图片不存在")
    path = _dataset_root(dataset_id) / "images" / img["filename"]
    if not path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    return FileResponse(str(path))


def _dataset_image(dataset_id: int, image_id: int):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    img = next((i for i in ds["images"] if i["id"] == image_id), None)
    if not img:
        raise HTTPException(status_code=404, detail="图片不存在")
    path = _dataset_root(dataset_id) / "images" / img["filename"]
    if not path.is_file():
        raise HTTPException(status_code=404, detail="文件不存在")
    return ds, img, path


@app.put("/api/datasets/{dataset_id}/images/{image_id}")
def dataset_image_caption(dataset_id: int, image_id: int, body: DatasetCaptionIn, user=Depends(auth.require_editor)):
    ds, img, _ = _dataset_image(dataset_id, image_id)
    caption = _append_trigger(body.caption, ds["trigger_word"])
    img2 = db.update_dataset_image(image_id, caption, "manual")
    _write_caption(dataset_id, img2)
    with db.connect() as conn:
        db.audit(conn, user, "dataset.caption_edit", "dataset:%s/image:%s" % (dataset_id, image_id))
        conn.commit()
    return {"ok": True, "image": {"id": image_id, "caption": caption, "caption_source": "manual"}}


@app.post("/api/datasets/{dataset_id}/images/{image_id}/caption")
def dataset_image_auto_caption(dataset_id: int, image_id: int, body: DatasetCaptionRunIn, user=Depends(auth.require_editor)):
    ds, img, path = _dataset_image(dataset_id, image_id)
    b64 = base64.b64encode(path.read_bytes()).decode()
    try:
        result = comfy.caption_image(b64, img["filename"], provider=body.provider, style=body.style)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="自动标注失败: " + str(exc))
    caption = _append_trigger(str(result.get("prompt") or ""), ds["trigger_word"])
    img2 = db.update_dataset_image(image_id, caption, str(result.get("source") or body.provider))
    _write_caption(dataset_id, img2)
    with db.connect() as conn:
        db.audit(conn, user, "dataset.caption_auto", "dataset:%s/image:%s" % (dataset_id, image_id), img2["caption_source"])
        conn.commit()
    return {"ok": True, "image": {"id": image_id, "caption": caption, "caption_source": img2["caption_source"]}}


@app.post("/api/datasets/{dataset_id}/caption-all")
def dataset_caption_all(dataset_id: int, body: DatasetCaptionRunIn, user=Depends(auth.require_editor)):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    done, failed = 0, []
    for img in ds["images"]:
        if img["caption"] and not body.overwrite:
            continue
        path = _dataset_root(dataset_id) / "images" / img["filename"]
        try:
            b64 = base64.b64encode(path.read_bytes()).decode()
            result = comfy.caption_image(b64, img["filename"], provider=body.provider, style=body.style)
            caption = _append_trigger(str(result.get("prompt") or ""), ds["trigger_word"])
            img2 = db.update_dataset_image(img["id"], caption, str(result.get("source") or body.provider))
            _write_caption(dataset_id, img2)
            done += 1
        except Exception as exc:
            failed.append({"id": img["id"], "filename": img["filename"], "error": str(exc)})
    with db.connect() as conn:
        db.audit(conn, user, "dataset.caption_all", "dataset:%s" % dataset_id, "done=%d failed=%d" % (done, len(failed)))
        conn.commit()
    return {"ok": True, "done": done, "failed": failed}


@app.get("/api/datasets/{dataset_id}/validate")
def dataset_validate(dataset_id: int, user=Depends(auth.current_user)):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    imgs = ds["images"]
    count = len(imgs)
    missing = [i["filename"] for i in imgs if not (i["caption"] or "").strip()]
    trigger = (ds["trigger_word"] or "").strip().lower()
    missing_trigger = [i["filename"] for i in imgs if trigger and i["caption"] and trigger not in i["caption"].lower()]
    min_count = 20 if ds["training_type"] == "style" else 15
    warnings = []
    if count < 5:
        warnings.append("图片少于 5 张，建议至少 %d 张" % min_count)
    elif count < min_count:
        warnings.append("图片数量 %d，低于建议的 %d 张" % (count, min_count))
    if missing:
        warnings.append("%d 张图片还没有标注" % len(missing))
    if missing_trigger:
        warnings.append("%d 条标注缺少触发词 %s" % (len(missing_trigger), ds["trigger_word"]))
    if not ds.get("base_model"):
        warnings.append("尚未选择训练底模")
    return {
        "ok": True, "count": count, "captions": count - len(missing),
        "missing_captions": missing, "missing_trigger": missing_trigger,
        "recommended_min": min_count, "warnings": warnings,
        "ready_for_annotation": count > 0,
    }


def _dataset_plan_payload(ds: Dict[str, Any], output_dir: str = "") -> Dict[str, Any]:
    payload = {
        "subject": ds.get("subject") or "我的角色",
        "trigger_word": ds.get("trigger_word") or "ohwx subject",
        "base_model": ds.get("base_model") or "Illustrious",
        "dataset_dir": str(_dataset_root(ds["id"]) / "images"),
        "style_notes": ds.get("style_notes") or "",
        "training_type": ds.get("training_type") or "character",
    }
    if output_dir:
        payload["output_dir"] = output_dir
    return payload


@app.post("/api/datasets/{dataset_id}/plan")
def dataset_plan(dataset_id: int, user=Depends(auth.require_editor)):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    try:
        result = comfy.lora_plan(_dataset_plan_payload(ds))
    except Exception as exc:
        raise HTTPException(status_code=502, detail="训练计划失败: " + str(exc))
    with db.connect() as conn:
        db.audit(conn, user, "dataset.plan", "dataset:%s" % dataset_id)
        conn.commit()
    return {"ok": True, "plan": result.get("plan") or result}


@app.post("/api/datasets/{dataset_id}/prepare")
def dataset_prepare(dataset_id: int, user=Depends(auth.require_editor)):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    root = _dataset_root(dataset_id)
    out = root / "training"
    try:
        result = comfy.lora_prepare(_dataset_plan_payload(ds, output_dir=str(out)))
    except Exception as exc:
        raise HTTPException(status_code=502, detail="准备训练文件失败: " + str(exc))
    db.update_dataset_fields(dataset_id, {"output_dir": str(out)})
    with db.connect() as conn:
        db.audit(conn, user, "dataset.prepare", "dataset:%s" % dataset_id, str(out))
        conn.commit()
    return {"ok": True, "result": result}


@app.post("/api/datasets/{dataset_id}/train/start")
def dataset_train_start(dataset_id: int, user=Depends(auth.require_editor)):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    out = ds.get("output_dir") or str(_dataset_root(dataset_id) / "training")
    try:
        result = comfy.lora_start(out)
    except Exception as exc:
        raise HTTPException(status_code=502, detail="启动训练失败: " + str(exc))
    if result.get("job_id"):
        db.update_dataset_fields(dataset_id, {"train_job_id": str(result["job_id"])})
    with db.connect() as conn:
        db.audit(conn, user, "dataset.train_start", "dataset:%s" % dataset_id, str(result.get("job_id") or ""))
        conn.commit()
    return {"ok": True, "result": result}


@app.get("/api/datasets/{dataset_id}/train/status")
def dataset_train_status(dataset_id: int, job_id: Optional[str] = None, user=Depends(auth.current_user)):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    jid = job_id or ds.get("train_job_id") or ""
    if not jid:
        return {"ok": False, "error": "还没有训练任务"}
    try:
        return {"ok": True, "job": comfy.lora_job(jid)}
    except Exception as exc:
        raise HTTPException(status_code=502, detail="查询训练状态失败: " + str(exc))


@app.get("/api/datasets/{dataset_id}/train/selfcheck")
def dataset_train_selfcheck(dataset_id: int, user=Depends(auth.current_user)):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    try:
        return comfy.lora_selfcheck(
            str(_dataset_root(dataset_id) / "images"),
            ds.get("base_model") or "Illustrious",
            ds.get("output_dir") or str(_dataset_root(dataset_id) / "training"),
        )
    except Exception as exc:
        raise HTTPException(status_code=502, detail="训练环境自检失败: " + str(exc))


@app.post("/api/datasets/{dataset_id}/open-folder")
def dataset_open_folder(dataset_id: int, target: str = "images", user=Depends(auth.require_editor)):
    ds = db.get_dataset(dataset_id)
    if not ds:
        raise HTTPException(status_code=404, detail="数据集不存在")
    root = _dataset_root(dataset_id)
    if target == "training":
        path = root / "training"
    elif target == "output":
        path = root / "training" / "model_output"
    else:
        path = root / "images"
    path.mkdir(parents=True, exist_ok=True)
    try:
        result = comfy.open_folder("dataset" if target == "images" else "output", str(path))
    except Exception as exc:
        raise HTTPException(status_code=502, detail="打开文件夹失败: " + str(exc))
    if result.get("ok") is False:
        raise HTTPException(status_code=502, detail=result.get("error") or "打开文件夹失败")
    return {"ok": True, "path": str(path), "result": result}


@app.get("/api/users")
def users_list(user=Depends(auth.require_admin)):
    return {"users": db.list_users()}


@app.post("/api/users")
def user_create(body: UserIn, user=Depends(auth.require_admin)):
    if body.role not in auth.ROLES:
        raise HTTPException(status_code=400, detail="角色只能是 admin / artist / viewer")
    try:
        u = db.create_user(body.username.strip(), auth.hash_password(body.password), body.role)
    except Exception:
        raise HTTPException(status_code=400, detail="用户名已存在")
    with db.connect() as conn:
        db.audit(conn, user, "user.create", "user:%s" % u["username"], u["role"])
        conn.commit()
    return {"ok": True, "user": u}


@app.patch("/api/users/{user_id}")
def user_update(user_id: int, body: UserUpdateIn, user=Depends(auth.require_admin)):
    if body.role is not None and body.role not in auth.ROLES:
        raise HTTPException(status_code=400, detail="角色只能是 admin / artist / viewer")
    if user_id == user["id"] and body.active is False:
        raise HTTPException(status_code=400, detail="不能禁用自己")
    pw_hash = auth.hash_password(body.password) if body.password else None
    if not db.update_user(user_id, role=body.role, active=body.active, password_hash=pw_hash):
        raise HTTPException(status_code=404, detail="用户不存在")
    with db.connect() as conn:
        db.audit(conn, user, "user.update", "user:%s" % user_id, "role=%s active=%s password=%s" % (body.role, body.active, bool(body.password)))
        conn.commit()
    return {"ok": True}


@app.delete("/api/users/{user_id}")
def user_delete(user_id: int, user=Depends(auth.require_admin)):
    if user_id == user["id"]:
        raise HTTPException(status_code=400, detail="不能删除自己")
    target = db.get_user(user_id)
    if not target:
        raise HTTPException(status_code=404, detail="用户不存在")
    if target["role"] == "admin":
        with db.connect() as conn:
            admins = int(conn.execute("SELECT COUNT(*) FROM users WHERE role='admin' AND active=1").fetchone()[0])
        if admins <= 1:
            raise HTTPException(status_code=409, detail="至少保留一个启用的管理员")
    db.delete_user(user_id)
    with db.connect() as conn:
        db.audit(conn, user, "user.delete", "user:%s" % target["username"])
        conn.commit()
    return {"ok": True}


@app.get("/api/audit")
def audit_list(limit: int = 200, user=Depends(auth.require_admin)):
    with db.connect() as conn:
        rows = conn.execute("SELECT * FROM audit_logs ORDER BY id DESC LIMIT ?", (min(max(limit, 1), 500),)).fetchall()
    return {"logs": [dict(r) for r in rows]}


@app.get("/")
def index():
    return FileResponse(str(config.WEB_DIR / "index.html"))


app.mount("/static", StaticFiles(directory=str(config.WEB_DIR)), name="static")
