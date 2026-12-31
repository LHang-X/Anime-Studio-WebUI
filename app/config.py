# -*- coding: utf-8 -*-
"""Runtime configuration for Anime Studio WebUI.

All paths are derived from environment variables or the project location;
no personal machine path or model name is hard-coded.
"""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = BASE_DIR / "web"


def _first_existing(candidates):
    for p in candidates:
        if p and Path(p).is_file():
            return Path(p)
    return None


def _plugin_dir():
    env = os.getenv("STUDIO_PLUGIN_DIR", "").strip()
    candidates = []
    if env:
        candidates.append(Path(env))
    # Sibling checkout of the open-source plugin.
    candidates.append(BASE_DIR.parent / "ComfyUI-DeepSeek-Prompt")
    comfy_root = os.getenv("COMFYUI_ROOT", "").strip()
    if comfy_root:
        candidates.append(Path(comfy_root) / "custom_nodes" / "ComfyUI-DeepSeek-Prompt")
    for p in candidates:
        if (p / "characters.json").is_file():
            return p
    return candidates[0] if candidates else None


DATA_DIR = Path(os.getenv("STUDIO_DATA_DIR", str(BASE_DIR / "data"))).resolve()
DB_PATH = DATA_DIR / "studio.db"
OUTPUT_DIR = DATA_DIR / "outputs"
COMFYUI_URL = os.getenv("STUDIO_COMFYUI_URL", "http://127.0.0.1:8188").rstrip("/")
COMFYUI_ROOT = Path(os.getenv("COMFYUI_ROOT", "")).resolve() if os.getenv("COMFYUI_ROOT", "").strip() else None
EMBEDDING_MODEL = os.getenv("STUDIO_EMBEDDING_MODEL", "BAAI/bge-small-zh-v1.5").strip()
VECTOR_DB_DIR = Path(os.getenv("STUDIO_VECTOR_DB_DIR", str(DATA_DIR / "chroma"))).resolve()
PLUGIN_DIR = _plugin_dir()
PLUGIN_CHARACTERS = _first_existing([
    (PLUGIN_DIR / "characters.json") if PLUGIN_DIR else None,
])
STUDIO_HOST = os.getenv("STUDIO_HOST", "127.0.0.1")
STUDIO_PORT = int(os.getenv("STUDIO_PORT", "8200"))
SESSION_DAYS = 7
MAX_BATCH_ITEMS = 30
COMFY_TIMEOUT = int(os.getenv("STUDIO_COMFY_TIMEOUT", "600"))
