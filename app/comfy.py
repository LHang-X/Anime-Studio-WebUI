# -*- coding: utf-8 -*-
"""Thin ComfyUI HTTP client. No inference code is duplicated here."""
import re
import time
from typing import Any, Dict, List, Optional

import requests

from . import config

ADULT_RE = re.compile(r"(porn|nsfw|hentai|xxx|sex)", re.I)


def classify_checkpoint(name: str) -> str:
    low = (name or "").lower()
    if "anima" in low:
        return "Anima"
    if any(k in low for k in ("wai", "illustrious", "noob", "animagine")):
        return "Illustrious"
    if "sdxl" in low or "sd_xl" in low:
        return "SDXL"
    if any(k in low for k in ("v1-5", "sd15", "sd1.5", "sd_1.5", "realisticvision", "realistic_vision")):
        return "SD1.5"
    return "Unknown"


def profile_for(family: str) -> Dict[str, Any]:
    if family == "Anima":
        return {"width": 1216, "height": 832, "steps": 30, "cfg": 4.2, "sampler_name": "er_sde", "scheduler": "simple", "hires_fix": True, "hires_scale": 1.35, "hires_denoise": 0.4}
    if family == "SD1.5":
        return {"width": 512, "height": 768, "steps": 20, "cfg": 7.0, "sampler_name": "euler_ancestral", "scheduler": "normal", "hires_fix": True, "hires_scale": 1.25, "hires_denoise": 0.35}
    return {"width": 1216, "height": 832, "steps": 30, "cfg": 5.5, "sampler_name": "euler_ancestral", "scheduler": "normal", "hires_fix": True, "hires_scale": 1.35, "hires_denoise": 0.4}


def _read_checkpoint_metadata(name: str) -> Dict[str, Any]:
    """Best-effort safetensors metadata read; never blocks a remote-only setup."""
    if not config.COMFYUI_ROOT:
        return {}
    path = config.COMFYUI_ROOT / "models" / "checkpoints" / name
    if not path.is_file():
        return {}
    try:
        from safetensors import safe_open
        with safe_open(str(path), framework="pt") as f:
            md = f.metadata() or {}
        if not isinstance(md, dict):
            return {}
        return {str(k): str(v) for k, v in md.items() if k in (
            "ss_base_model_version", "modelspec.architecture", "modelspec.title",
            "modelspec.description", "ss_sd_model_name",
        )}
    except Exception:
        return {}


def _family_from_metadata(md: Dict[str, Any], fallback: str) -> str:
    text = " ".join(str(v) for v in md.values()).lower()
    if "anima" in text:
        return "Anima"
    if "illustrious" in text:
        return "Illustrious"
    if "sdxl" in text:
        return "SDXL"
    if "sd1.5" in text or "sd_v1" in text or "v1-5" in text:
        return "SD1.5"
    return fallback


def _get(url: str, timeout: int = 20):
    r = requests.get(config.COMFYUI_URL + url, timeout=timeout)
    r.raise_for_status()
    return r.json()


def health() -> Dict[str, Any]:
    try:
        stats = _get("/system_stats", timeout=5)
        info = _get("/object_info/CheckpointLoaderSimple", timeout=10)
        choices = (((info.get("CheckpointLoaderSimple") or {}).get("input") or {}).get("required") or {}).get("ckpt_name") or [[]]
        total = len(choices[0] if choices else [])
        return {"ok": True, "comfyui": config.COMFYUI_URL, "connected": True, "devices": len(stats.get("devices") or []), "checkpoint_count": total}
    except Exception as exc:
        return {"ok": False, "comfyui": config.COMFYUI_URL, "connected": False, "error": str(exc)}


def get_checkpoints() -> List[Dict[str, Any]]:
    info = _get("/object_info/CheckpointLoaderSimple")
    choices = (((info.get("CheckpointLoaderSimple") or {}).get("input") or {}).get("required") or {}).get("ckpt_name") or [[]]
    names = [str(n) for n in (choices[0] if choices else []) if str(n)]
    safe = [n for n in names if not ADULT_RE.search(n)]
    items = []
    for n in safe:
        md = _read_checkpoint_metadata(n)
        fam = _family_from_metadata(md, classify_checkpoint(n))
        items.append({"name": n, "family": fam, "profile": profile_for(fam), "metadata": md})
    return items


def auto_checkpoint(models: List[Dict[str, Any]]) -> Optional[str]:
    if not models:
        return None
    names = [m["name"] for m in models]
    for pat in (r"(wai|illustrious)", r"(noob|animagine|anything|sd_xl|sdxl)"):
        hit = sorted(n for n in names if re.search(pat, n, re.I))
        if hit:
            return hit[0]
    return sorted(names)[0]


def get_loras() -> List[str]:
    try:
        info = _get("/object_info/LoraLoader")
        choices = (((info.get("LoraLoader") or {}).get("input") or {}).get("required") or {}).get("lora_name") or [[]]
        return [str(n) for n in (choices[0] if choices else []) if str(n) and str(n).lower() != "none" and not ADULT_RE.search(str(n))]
    except Exception:
        return []


DEFAULT_SAMPLERS = ["euler_ancestral", "euler", "er_sde", "dpmpp_2m", "dpmpp_2m_sde"]
DEFAULT_SCHEDULERS = ["normal", "karras", "simple", "beta", "ddim_uniform"]
_OPTS_CACHE: Dict[str, Any] = {"ts": 0.0, "data": None}


def get_sampler_options(force: bool = False) -> Dict[str, List[str]]:
    """Read sampler/scheduler choices from the local ComfyUI instead of assuming a fixed set."""
    now = time.time()
    if not force and _OPTS_CACHE["data"] and now - _OPTS_CACHE["ts"] < 60:
        return _OPTS_CACHE["data"]
    out = {"samplers": list(DEFAULT_SAMPLERS), "schedulers": list(DEFAULT_SCHEDULERS)}
    try:
        info = _get("/object_info/KSampler")
        req = (((info.get("KSampler") or {}).get("input") or {}).get("required") or {})
        for key, target in (("sampler_name", "samplers"), ("scheduler", "schedulers")):
            spec = req.get(key) or []
            choices = spec[0] if spec and isinstance(spec[0], list) else []
            values = [str(x) for x in choices if str(x)]
            if values:
                out[target] = values
    except Exception:
        pass
    _OPTS_CACHE.update({"ts": now, "data": out})
    return out


def get_anima_assets() -> Dict[str, Any]:
    """Check the Anima base stack (UNET + Qwen text encoder + Qwen VAE) locally."""
    out = {"ok": False, "unet": "", "clip": "", "vae": ""}
    if not config.COMFYUI_ROOT:
        return out
    def pick(sub: str, needles: tuple) -> str:
        folder = config.COMFYUI_ROOT / "models" / sub
        if not folder.is_dir():
            return ""
        for p in sorted(folder.glob("*")):
            if p.is_file() and any(n in p.name.lower() for n in needles):
                return p.name
        return ""
    try:
        out["unet"] = pick("diffusion_models", ("anima",))
        out["clip"] = pick("text_encoders", ("qwen_3_06b", "qwen"))
        out["vae"] = pick("vae", ("qwen_image_vae",))
    except Exception:
        pass
    out["ok"] = bool(out["unet"] and out["clip"] and out["vae"])
    return out


def runtime_selfcheck() -> Dict[str, Any]:
    checks: List[Dict[str, Any]] = []
    def add(cid: str, label: str, ok: bool, detail: str = "", level: str = "critical"):
        checks.append({"id": cid, "label": label, "ok": bool(ok), "detail": str(detail), "level": level})
    h = health()
    add("comfyui", "ComfyUI", h.get("connected"), h.get("comfyui") or h.get("error", ""))
    opts = get_sampler_options(force=True)
    add("samplers", "采样器列表", bool(opts.get("samplers")), ", ".join(opts.get("samplers", [])[:6]), "warn")
    add("schedulers", "调度器列表", bool(opts.get("schedulers")), ", ".join(opts.get("schedulers", [])[:6]), "warn")
    if h.get("connected"):
        try:
            ckpts = get_checkpoints()
            add("checkpoints", "本机底模", bool(ckpts), "%d 个" % len(ckpts))
        except Exception as exc:
            add("checkpoints", "本机底模", False, str(exc))
        try:
            loras = get_loras()
            add("loras", "本机 LoRA", True, "%d 个" % len(loras), "warn")
        except Exception as exc:
            add("loras", "本机 LoRA", False, str(exc), "warn")
    anima = get_anima_assets()
    add("anima", "Anima 组件", anima["ok"], "UNET=%s / CLIP=%s / VAE=%s" % (anima["unet"] or "-", anima["clip"] or "-", anima["vae"] or "-"), "warn")
    if config.COMFYUI_ROOT:
        wd14 = config.COMFYUI_ROOT / "models" / "wd14" / "model-v3.onnx"
        add("wd14", "WD14 标注模型", wd14.is_file(), str(wd14) if wd14.is_file() else "未找到；可用模板兜底或视觉 API", "warn")
    return {"ok": all(c["ok"] for c in checks if c["level"] == "critical"), "checks": checks, "samplers": opts.get("samplers", []), "schedulers": opts.get("schedulers", []), "anima": anima}


def expand_prompt(text: str) -> str:
    """Use the installed plugin's local prompt endpoint; fall back to original text."""
    try:
        r = requests.post(
            config.COMFYUI_URL + "/cdp/prompt/tool",
            json={"action": "expand", "text": text, "max_tokens": 5000},
            timeout=60,
        )
        data = r.json()
        if data.get("ok") and str(data.get("result") or "").strip():
            return str(data["result"]).strip()
    except Exception:
        pass
    return text


def submit_generation(inputs: Dict[str, Any]) -> str:
    payload = {
        "prompt": {"1": {"class_type": "AutoImageGenerator", "inputs": inputs}},
        "client_id": "anime-studio-webui",
    }
    r = requests.post(config.COMFYUI_URL + "/prompt", json=payload, timeout=60)
    try:
        data = r.json()
    except Exception:
        data = {}
    if r.status_code >= 400 or data.get("node_errors") or data.get("error"):
        raise RuntimeError("ComfyUI 提交失败: " + str(data.get("node_errors") or data.get("error") or r.text[:300]))
    prompt_id = data.get("prompt_id")
    if not prompt_id:
        raise RuntimeError("ComfyUI 未返回 prompt_id")
    return str(prompt_id)


def wait_for_images(prompt_id: str, timeout: int = None, cancel_check=None) -> List[Dict[str, Any]]:
    timeout = timeout or config.COMFY_TIMEOUT
    deadline = time.time() + timeout
    while time.time() < deadline:
        if cancel_check and cancel_check():
            raise RuntimeError("任务已取消")
        try:
            history = _get("/history/" + prompt_id, timeout=20)
        except Exception:
            history = {}
        entry = history.get(prompt_id)
        if entry:
            status = entry.get("status") or {}
            if status.get("status_str") == "error":
                raise RuntimeError("ComfyUI 执行失败: " + str(status.get("messages") or "")[:500])
            outputs = entry.get("outputs") or {}
            images: List[Dict[str, Any]] = []
            for node in outputs.values():
                for im in (node or {}).get("images", []) or []:
                    images.append(im)
            if images:
                return images
            if status.get("completed"):
                raise RuntimeError("任务完成但没有返回图片")
        time.sleep(1.5)
    raise RuntimeError("等待 ComfyUI 出图超时")


def download_image(image: Dict[str, Any]) -> bytes:
    params = {
        "filename": image.get("filename", ""),
        "subfolder": image.get("subfolder", ""),
        "type": image.get("type", "temp"),
    }
    r = requests.get(config.COMFYUI_URL + "/view", params=params, timeout=60)
    r.raise_for_status()
    return r.content


def _plugin_post(path: str, payload: Dict[str, Any], timeout: int = 180) -> Dict[str, Any]:
    r = requests.post(config.COMFYUI_URL + path, json=payload, timeout=timeout)
    try:
        data = r.json()
    except Exception:
        data = {}
    if r.status_code >= 400 or data.get("ok") is False:
        raise RuntimeError(str(data.get("error") or ("插件接口失败: HTTP %s" % r.status_code)))
    return data


def _plugin_get(path: str, timeout: int = 60) -> Dict[str, Any]:
    r = requests.get(config.COMFYUI_URL + path, timeout=timeout)
    try:
        data = r.json()
    except Exception:
        data = {}
    if r.status_code >= 400 or data.get("ok") is False:
        raise RuntimeError(str(data.get("error") or ("插件接口失败: HTTP %s" % r.status_code)))
    return data


def caption_image(image_base64: str, filename: str, provider: str = "wd14", style: str = "tags") -> Dict[str, Any]:
    return _plugin_post("/cdp/caption", {
        "image_base64": image_base64, "filename": filename,
        "provider": provider or "wd14", "style": style or "tags",
    }, timeout=300)


def lora_plan(payload: Dict[str, Any]) -> Dict[str, Any]:
    return _plugin_post("/cdp/lora/plan", payload)


def lora_prepare(payload: Dict[str, Any]) -> Dict[str, Any]:
    return _plugin_post("/cdp/lora/prepare", payload, timeout=300)


def lora_start(output_dir: str) -> Dict[str, Any]:
    return _plugin_post("/cdp/lora/start", {"output_dir": output_dir}, timeout=120)


def lora_job(job_id: str) -> Dict[str, Any]:
    return _plugin_get("/cdp/lora/job?id=" + requests.utils.quote(str(job_id)), timeout=60)


def lora_selfcheck(dataset_dir: str, base_model: str, output_dir: str = "") -> Dict[str, Any]:
    query = "dataset_dir=%s&base_model=%s" % (
        requests.utils.quote(str(dataset_dir or "")), requests.utils.quote(str(base_model or ""))
    )
    if output_dir:
        query += "&output_dir=" + requests.utils.quote(str(output_dir))
    return _plugin_get("/cdp/selfcheck?" + query, timeout=90)


def open_folder(kind: str, path: str) -> Dict[str, Any]:
    return _plugin_post("/cdp/lora/open_folder", {"kind": kind, "path": path}, timeout=30)
