# -*- coding: utf-8 -*-
"""Persistent Chroma vector store for the Studio knowledge base.

Uses BGE-small-zh-v1.5 embeddings (app.embeddings). Chroma is imported from the
project-local .deps-vector directory so host Python (ComfyUI's venv) stays clean.
If any dependency/model is missing the caller falls back to lexical retrieval.
"""
import sys
from pathlib import Path
from typing import Any, Dict, List

import numpy as np  # load host numpy before adding the isolated dependency directory

from . import config, db, embeddings

# Load the host's transformers/tokenizers first. Chroma's isolated dependency
# directory ships a newer tokenizers release that is incompatible with the
# transformers version bundled by ComfyUI (4.44.x expects tokenizers<0.20).
try:
    import tokenizers  # noqa: F401
    import transformers  # noqa: F401
except Exception:
    pass

_VEC_DEPS = Path(__file__).resolve().parent.parent / ".deps-vector"
if _VEC_DEPS.is_dir() and str(_VEC_DEPS) not in sys.path:
    sys.path.insert(0, str(_VEC_DEPS))

# Host venvs (e.g. ComfyUI) may already have a different opentelemetry version
# loaded by langsmith/host tooling. Drop host copies so Chroma's pinned set loads
# consistently from .deps-vector.
for _name in list(sys.modules):
    if _name == "opentelemetry" or _name.startswith("opentelemetry."):
        _mod = sys.modules.get(_name)
        _file = str(getattr(_mod, "__file__", "") or "")
        if _file and ".deps-vector" not in _file:
            sys.modules.pop(_name, None)

try:
    import chromadb
    from chromadb.config import Settings

    CHROMA_AVAILABLE = True
    CHROMA_ERROR = ""
except Exception as exc:  # pragma: no cover
    chromadb = None
    Settings = None
    CHROMA_AVAILABLE = False
    CHROMA_ERROR = str(exc)

COLLECTION_NAME = "knowledge_bge_small_zh_v1"


def _collection():
    if not CHROMA_AVAILABLE:
        raise RuntimeError("chromadb unavailable: " + CHROMA_ERROR)
    config.VECTOR_DB_DIR.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(
        path=str(config.VECTOR_DB_DIR),
        settings=Settings(anonymized_telemetry=False, allow_reset=False),
    )
    return client.get_or_create_collection(
        name=COLLECTION_NAME, metadata={"hnsw:space": "cosine"}, embedding_function=None
    )


def sync_index() -> Dict[str, Any]:
    chunks = db.all_knowledge_chunks()
    col = _collection()
    try:
        existing = set(col.get(include=[])["ids"])
    except Exception:
        existing = set(col.get()["ids"])
    desired = {"chunk_%d" % c["id"] for c in chunks}
    stale = sorted(existing - desired)
    if stale:
        col.delete(ids=stale)
    missing = [c for c in chunks if ("chunk_%d" % c["id"]) not in existing]
    added = 0
    if missing:
        if not embeddings.available():
            raise RuntimeError(embeddings.status().get("error") or "embedding model unavailable")
        for start in range(0, len(missing), 32):
            batch = missing[start:start + 32]
            vecs = embeddings.embed_texts([c["text"] for c in batch])
            col.add(
                ids=["chunk_%d" % c["id"] for c in batch],
                documents=[c["text"] for c in batch],
                metadatas=[{
                    "doc_id": int(c["doc_id"]), "doc_name": c["doc_name"],
                    "chunk_index": int(c["chunk_index"]), "source": c["doc_source"],
                } for c in batch],
                embeddings=vecs,
            )
            added += len(batch)
    return {"ok": True, "chunks": len(chunks), "added": added, "removed": len(stale), "count": int(col.count())}


def search(query: str, top_k: int = 8) -> Dict[str, Any]:
    if not CHROMA_AVAILABLE:
        return {"ok": False, "error": CHROMA_ERROR, "hits": []}
    if not embeddings.available():
        return {"ok": False, "error": embeddings.status().get("error") or "embedding model unavailable", "hits": []}
    col = _collection()
    try:
        if int(col.count()) == 0:
            sync_index()
        total = int(col.count())
        if total == 0:
            return {"ok": True, "hits": []}
        qvec = embeddings.embed_query(query)
        res = col.query(
            query_embeddings=[qvec], n_results=min(max(1, top_k), total),
            include=["documents", "metadatas", "distances"],
        )
    except Exception as exc:
        return {"ok": False, "error": str(exc), "hits": []}
    hits = []
    for i, cid in enumerate((res.get("ids") or [[]])[0]):
        meta = ((res.get("metadatas") or [[]])[0][i]) or {}
        dist = ((res.get("distances") or [[]])[0][i]) if res.get("distances") else 1.0
        sim = max(0.0, 1.0 - float(dist))
        hits.append({
            "chunk_id": cid, "doc_id": int(meta.get("doc_id", 0)),
            "doc_name": meta.get("doc_name", ""), "chunk_index": int(meta.get("chunk_index", 0)),
            "source": meta.get("source", ""),
            "text": ((res.get("documents") or [[]])[0][i]) or "",
            "vector": round(sim, 4),
        })
    return {"ok": True, "hits": hits}


def delete_doc(doc_id: int) -> None:
    try:
        col = _collection()
        col.delete(where={"doc_id": int(doc_id)})
    except Exception:
        pass


def reindex() -> Dict[str, Any]:
    if not CHROMA_AVAILABLE:
        raise RuntimeError("chromadb unavailable: " + CHROMA_ERROR)
    try:
        client = chromadb.PersistentClient(
            path=str(config.VECTOR_DB_DIR),
            settings=Settings(anonymized_telemetry=False, allow_reset=False),
        )
        try:
            client.delete_collection(COLLECTION_NAME)
        except Exception:
            pass
    except Exception:
        pass
    return sync_index()


def status() -> Dict[str, Any]:
    out = {
        "chroma_available": CHROMA_AVAILABLE,
        "chroma_error": CHROMA_ERROR,
        "collection": COLLECTION_NAME,
        "path": str(config.VECTOR_DB_DIR),
        "count": 0,
        "embedding": embeddings.status(),
    }
    if CHROMA_AVAILABLE:
        try:
            out["count"] = int(_collection().count())
        except Exception as exc:
            out["chroma_error"] = str(exc)
    return out
