# -*- coding: utf-8 -*-
"""OpenAI-compatible LLM integration for the Studio, with a LangChain prompt chain.

No API key is bundled. The admin configures it in AI settings (stored locally
in data/ai_config.json) or via STUDIO_LLM_* environment variables.
"""
import json
import os
import sys
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests

from . import config

# Keep optional dependencies local to the project instead of polluting ComfyUI's venv.
_DEPS = Path(__file__).resolve().parent.parent / ".deps"
if _DEPS.is_dir() and str(_DEPS) not in sys.path:
    sys.path.append(str(_DEPS))

try:
    from langchain_core.output_parsers import StrOutputParser
    from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
    from langchain_openai import ChatOpenAI

    HAS_LANGCHAIN = True
    LANGCHAIN_IMPORT_ERROR = ""
except Exception as exc:  # pragma: no cover - fallback path is exercised only without deps
    HAS_LANGCHAIN = False
    LANGCHAIN_IMPORT_ERROR = str(exc)

CONFIG_PATH = config.DATA_DIR / "ai_config.json"
DEFAULT_BASE_URL = "https://api.deepseek.com/v1"
DEFAULT_MODEL = "deepseek-chat"

SYSTEM_EXPAND = """你是二次元出图工作室的提示词工程师，负责把用户的简短想法写成可直接送入 SDXL / Illustrious / Anima 的英文图像提示词。

规则：
1. 保留用户指定的角色名、动作、服装、构图、镜头、场景和画风，不得替换主体。
2. positive 使用 Danbooru 风格的英文标签，逗号分隔，质量词简短，不要堆砌同义词。
3. negative 给出通用的低质量、畸形、水印、多余文字等负面词。
4. 如果用户写了角色标签（如 aemeath (wuthering waves)），必须原样保留在 positive 中。
5. 用户没有明确要求时，不主动加入成人、裸露或性暗示内容；不生成涉及未成年人的性化内容。
6. 只输出一个 JSON 对象，不要 Markdown 代码块，不要额外解释：
{"positive": "...", "negative": "...", "tags": ["..."], "notes": "简短中文说明"}
"""

SYSTEM_COACH = """你是 Anime Studio 的提示词教练。用简体中文回答，先给结论，再给可执行修改。
你熟悉二次元图像提示词：主体、角色、服装、动作、镜头、构图、光线、画风、质量词和负面词。
帮用户把模糊中文想法改成可复用的标签结构，并解释为什么这样改。不要编造不存在的模型或功能。"""

MODE_HINTS = {
    "anime": "通用二次元插画",
    "character": "角色立绘/角色一致性，优先保留角色身份和外观标签",
    "style": "画风探索，突出画面风格、笔触、色彩和上色方式",
    "tags": "只要高密度 Danbooru 标签，不要自然语言长句",
    "scene": "场景/氛围，突出环境、构图、镜头和光影",
}


def _config_path() -> Path:
    return CONFIG_PATH


def _read_file_config() -> Dict[str, Any]:
    try:
        data = json.loads(_config_path().read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def load_config() -> Dict[str, Any]:
    file_cfg = _read_file_config()
    base_url = (os.getenv("STUDIO_LLM_BASE_URL") or file_cfg.get("base_url") or DEFAULT_BASE_URL).strip()
    model = (os.getenv("STUDIO_LLM_MODEL") or file_cfg.get("model") or DEFAULT_MODEL).strip()
    env_key = (os.getenv("STUDIO_LLM_API_KEY") or "").strip()
    file_key = str(file_cfg.get("api_key") or "").strip()
    api_key = env_key or file_key
    try:
        temperature = float(file_cfg.get("temperature", 0.6))
    except Exception:
        temperature = 0.6
    try:
        max_tokens = int(file_cfg.get("max_tokens", 900))
    except Exception:
        max_tokens = 900
    return {
        "base_url": base_url,
        "model": model,
        "api_key": api_key,
        "temperature": max(0.0, min(2.0, temperature)),
        "max_tokens": max(128, min(4096, max_tokens)),
        "key_source": "env" if env_key else ("file" if file_key else "none"),
    }


def is_configured(cfg: Optional[Dict[str, Any]] = None) -> bool:
    cfg = cfg or load_config()
    return bool(cfg.get("base_url") and cfg.get("model") and cfg.get("api_key"))


def save_config(data: Dict[str, Any]) -> Dict[str, Any]:
    file_cfg = _read_file_config()
    if data.get("base_url") is not None:
        base_url = str(data["base_url"]).strip().rstrip("/")
        if not (base_url.startswith("http://") or base_url.startswith("https://")):
            raise ValueError("base_url 必须以 http:// 或 https:// 开头")
        file_cfg["base_url"] = base_url
    if data.get("model") is not None:
        model = str(data["model"]).strip()
        if not model:
            raise ValueError("model 不能为空")
        file_cfg["model"] = model
    if data.get("temperature") is not None:
        file_cfg["temperature"] = max(0.0, min(2.0, float(data["temperature"])))
    if data.get("max_tokens") is not None:
        file_cfg["max_tokens"] = max(128, min(4096, int(data["max_tokens"])))
    if data.get("clear_key"):
        file_cfg.pop("api_key", None)
    if data.get("api_key"):
        file_cfg["api_key"] = str(data["api_key"]).strip()
    _config_path().parent.mkdir(parents=True, exist_ok=True)
    _config_path().write_text(json.dumps(file_cfg, ensure_ascii=False, indent=2), encoding="utf-8")
    try:
        os.chmod(_config_path(), 0o600)
    except OSError:
        pass
    return public_settings()


def public_settings() -> Dict[str, Any]:
    cfg = load_config()
    key = cfg.get("api_key") or ""
    hint = ("****" + key[-4:]) if len(key) >= 4 else ("****" if key else "")
    return {
        "base_url": cfg["base_url"],
        "model": cfg["model"],
        "temperature": cfg["temperature"],
        "max_tokens": cfg["max_tokens"],
        "has_key": bool(key),
        "key_source": cfg["key_source"],
        "key_hint": hint,
        "configured": is_configured(cfg),
        "langchain_available": HAS_LANGCHAIN,
        "langchain_error": LANGCHAIN_IMPORT_ERROR if not HAS_LANGCHAIN else "",
        "engine": "langchain" if HAS_LANGCHAIN else "openai-compatible-fallback",
    }


def _raw_chat(cfg: Dict[str, Any], messages: List[Dict[str, str]], temperature: Optional[float] = None, max_tokens: Optional[int] = None) -> str:
    if not is_configured(cfg):
        raise RuntimeError("尚未配置 LLM API：请在 AI 设置中填写 Base URL、API Key 和模型")
    url = cfg["base_url"].rstrip("/") + "/chat/completions"
    body = {
        "model": cfg["model"],
        "messages": messages,
        "temperature": cfg["temperature"] if temperature is None else temperature,
        "max_tokens": cfg["max_tokens"] if max_tokens is None else max_tokens,
        "stream": False,
    }
    try:
        r = requests.post(url, headers={"Authorization": "Bearer " + cfg["api_key"], "Content-Type": "application/json"},
                          json=body, timeout=120)
    except requests.RequestException as exc:
        raise RuntimeError("LLM 请求失败: " + str(exc))
    if r.status_code >= 400:
        detail = ""
        try:
            data = r.json()
            error = data.get("error")
            detail = error.get("message") if isinstance(error, dict) else str(error or data)
        except Exception:
            detail = r.text[:300]
        raise RuntimeError("LLM 返回 HTTP %s: %s" % (r.status_code, detail[:400]))
    try:
        data = r.json()
        message = (data.get("choices") or [{}])[0].get("message") or {}
    except Exception:
        raise RuntimeError("LLM 返回无法解析的 JSON")
    content = message.get("content") or ""
    if not content and message.get("reasoning_content"):
        raise RuntimeError("模型只返回了 reasoning_content，content 为空；请增大 max_tokens 或换用非推理模型")
    if not content:
        raise RuntimeError("LLM 返回了空内容")
    return str(content)


def _config_for_chain(cfg: Dict[str, Any]):
    return ChatOpenAI(
        model=cfg["model"], api_key=cfg["api_key"], base_url=cfg["base_url"],
        temperature=cfg["temperature"], max_tokens=cfg["max_tokens"], timeout=120, max_retries=1,
    )


def _extract_json(text: str) -> Optional[Dict[str, Any]]:
    raw = (text or "").strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:]
    candidates = [raw]
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end > start:
        candidates.append(raw[start:end + 1])
    for cand in candidates:
        try:
            data = json.loads(cand)
            if isinstance(data, dict):
                return data
        except Exception:
            continue
    return None


def expand_prompt(idea: str, mode: str = "anime", language: str = "auto", extra: str = "", use_rag: bool = False) -> Dict[str, Any]:
    idea = (idea or "").strip()
    if not idea:
        raise ValueError("idea 不能为空")
    cfg = load_config()
    if not is_configured(cfg):
        raise RuntimeError("尚未配置 LLM API：请管理员在 AI 设置中填写 Base URL、API Key 和模型")
    mode = mode if mode in MODE_HINTS else "anime"
    rag_context = ""
    sources: List[Dict[str, Any]] = []
    retrieval_mode = "none"
    if use_rag:
        from . import rag
        r = rag.retrieve(idea, top_k=4)
        sources = r.get("hits") or []
        retrieval_mode = r.get("mode") or "none"
        if sources:
            rag_context = "\n\n知识库检索结果（只作为提示词参考；不确定时以用户要求为准，不要编造来源）：\n" + "\n".join(
                "[%d] 《%s》#%d：%s" % (i + 1, h["doc_name"], h["chunk_index"], h["text"][:700])
                for i, h in enumerate(sources)
            )
    user_msg = (
        "用户想法：\n%s\n\n模式：%s（%s）\n语言偏好：%s\n额外要求：%s\n\n请按要求输出 JSON。"
        % (idea, mode, MODE_HINTS[mode], language or "auto", extra.strip() or "无")
    ) + rag_context
    if HAS_LANGCHAIN:
        # Pass the system prompt as a variable so JSON braces in SYSTEM_EXPAND are not parsed as template variables.
        template = ChatPromptTemplate.from_messages([("system", "{system_prompt}"), ("human", "{user_msg}")])
        engine = "langchain"
    else:
        template = None
        engine = "openai-compatible-fallback"
    try:
        if template is not None:
            chain = template | _config_for_chain(cfg) | StrOutputParser()
            raw = chain.invoke({"system_prompt": SYSTEM_EXPAND, "user_msg": user_msg})
        else:
            raw = _raw_chat(cfg, [{"role": "system", "content": SYSTEM_EXPAND}, {"role": "user", "content": user_msg}])
    except Exception as exc:
        if isinstance(exc, (ValueError, RuntimeError)):
            raise
        raise RuntimeError("LLM 扩写失败: " + str(exc))
    parsed = _extract_json(raw)
    if parsed is None:
        parsed = {"positive": raw.strip(), "negative": "", "tags": [], "notes": "模型未返回 JSON，已按原文使用"}
    positive = str(parsed.get("positive") or "").strip()
    negative = str(parsed.get("negative") or "").strip()
    tags = parsed.get("tags") if isinstance(parsed.get("tags"), list) else []
    return {
        "positive": positive, "negative": negative,
        "tags": [str(t) for t in tags[:80]],
        "notes": str(parsed.get("notes") or ""),
        "engine": engine, "model": cfg["model"], "mode": mode,
        "sources": [{"doc_id": h["doc_id"], "doc_name": h["doc_name"], "chunk_index": h["chunk_index"],
                     "score": h["score"], "text": h["text"][:300]} for h in sources],
        "retrieval_mode": retrieval_mode,
    }


def expand_batch(ideas: List[str], mode: str = "anime", language: str = "auto", extra: str = "", limit: int = 12, use_rag: bool = False) -> List[Dict[str, Any]]:
    out = []
    for idea in (ideas or [])[:max(1, limit)]:
        idea = str(idea).strip()
        if not idea:
            continue
        try:
            out.append({"idea": idea, "ok": True, **expand_prompt(idea, mode, language, extra, use_rag=use_rag)})
        except Exception as exc:
            out.append({"idea": idea, "ok": False, "error": str(exc)})
    return out


def chat(messages: List[Dict[str, str]], system: str = "") -> Dict[str, Any]:
    cfg = load_config()
    if not is_configured(cfg):
        raise RuntimeError("尚未配置 LLM API：请管理员在 AI 设置中填写 Base URL、API Key 和模型")
    history = []
    for m in (messages or [])[-20:]:
        role = m.get("role") if isinstance(m, dict) else "user"
        content = str(m.get("content") or "").strip() if isinstance(m, dict) else str(m)
        if role in ("user", "assistant") and content:
            history.append((role, content))
    if not history:
        raise ValueError("messages 不能为空")
    sys_prompt = (system or SYSTEM_COACH).strip()
    try:
        if HAS_LANGCHAIN:
            template = ChatPromptTemplate.from_messages([("system", "{system_prompt}"), MessagesPlaceholder("history")])
            chain = template | _config_for_chain(cfg) | StrOutputParser()
            reply = chain.invoke({"system_prompt": sys_prompt, "history": history})
            engine = "langchain"
        else:
            raw_messages = [{"role": "system", "content": sys_prompt}] + [{"role": r, "content": c} for r, c in history]
            reply = _raw_chat(cfg, raw_messages)
            engine = "openai-compatible-fallback"
    except Exception as exc:
        if isinstance(exc, (ValueError, RuntimeError)):
            raise
        raise RuntimeError("LLM 对话失败: " + str(exc))
    return {"reply": str(reply), "engine": engine, "model": cfg["model"]}


def test_connection() -> Dict[str, Any]:
    cfg = load_config()
    t0 = time.time()
    try:
        result = chat([{"role": "user", "content": "请只回复：连接成功"}], system="你是连接测试助手，只回复：连接成功")
    except Exception as exc:
        return {"ok": False, "error": str(exc), "model": cfg.get("model"), "base_url": cfg.get("base_url"), "elapsed_ms": int((time.time() - t0) * 1000)}
    return {"ok": True, "reply": result.get("reply", "")[:200], "engine": result.get("engine"), "model": cfg.get("model"),
            "base_url": cfg.get("base_url"), "elapsed_ms": int((time.time() - t0) * 1000)}
