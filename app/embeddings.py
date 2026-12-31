# -*- coding: utf-8 -*-
"""Local Chinese embedding using BGE-small-zh-v1.5 via transformers/torch.

If the model files are absent (or transformers/torch is not installed), callers
should fall back to the lightweight lexical path. Model files are not bundled
in the release zip; place them in data/models/embeddings/bge-small-zh-v1.5 or
run scripts/download_embedding.py.
"""
import os
import threading
from pathlib import Path
from typing import List, Optional

from . import config

_LOCK = threading.Lock()
_MODEL = None
_TOKENIZER = None
_ERROR = ""
_TRIED = False


def model_dir() -> Path:
    env = os.getenv("STUDIO_EMBEDDING_DIR", "").strip()
    if env:
        return Path(env).resolve()
    return (config.DATA_DIR / "models" / "embeddings" / "bge-small-zh-v1.5").resolve()


def _ensure_loaded() -> bool:
    global _MODEL, _TOKENIZER, _ERROR, _TRIED
    if _MODEL is not None:
        return True
    if _TRIED:
        return False
    with _LOCK:
        if _MODEL is not None:
            return True
        if _TRIED:
            return False
        _TRIED = True
        path = model_dir()
        try:
            import torch  # noqa: F401
            from transformers import AutoModel, AutoTokenizer
            if not (path / "config.json").is_file():
                _ERROR = "embedding model files not found at %s" % path
                return False
            _TOKENIZER = AutoTokenizer.from_pretrained(str(path), local_files_only=True)
            _MODEL = AutoModel.from_pretrained(str(path), local_files_only=True)
            _MODEL.eval()
            if torch.cuda.is_available():
                # CPU keeps VRAM free for ComfyUI generation; BGE-small is fast on CPU.
                pass
            _ERROR = ""
            return True
        except Exception as exc:
            _ERROR = str(exc)
            _MODEL = None
            _TOKENIZER = None
            return False


def available() -> bool:
    return _ensure_loaded()


def status() -> dict:
    ok = _ensure_loaded()
    return {
        "available": ok,
        "model": config.EMBEDDING_MODEL,
        "dim": 512 if ok else None,
        "dir": str(model_dir()),
        "error": _ERROR,
    }


def embed_texts(texts: List[str], query: bool = False, max_length: int = 256) -> List[List[float]]:
    if not _ensure_loaded():
        raise RuntimeError(_ERROR or "embedding model unavailable")
    import torch
    if query:
        prefix = "为这个句子生成表示以用于检索相关文章："
        texts = [prefix + str(t) for t in texts]
    enc = _TOKENIZER(list(texts), padding=True, truncation=True, max_length=max_length, return_tensors="pt")
    with torch.no_grad():
        out = _MODEL(**enc)
        vecs = out.last_hidden_state[:, 0]
        vecs = torch.nn.functional.normalize(vecs, dim=-1)
    return vecs.cpu().tolist()


def embed_query(text: str) -> List[float]:
    return embed_texts([text], query=True)[0]
