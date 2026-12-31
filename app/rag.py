# -*- coding: utf-8 -*-
"""Small local retrieval layer for prompt knowledge: BM25 + hashed n-gram vectors.

No neural embedding model is required. The hashed vector is a lexical feature
vector, not a pretrained semantic embedding; it is combined with BM25 and can be
replaced by a real embedding API later without changing the API contract.
"""
import hashlib
import math
import re
from collections import Counter
from typing import Any, Dict, List

from . import db, vector_store

VECTOR_DIM = 512
RETRIEVAL_MODE = "bm25+hashed-ngram-vector"
HYBRID_MODE = "bm25+bge-small-zh-v1.5+chromadb"

EVAL_CASES = [
    ("角色脸型不稳定，LoRA 强度怎么调？", "角色一致性"),
    ("LoRA 训练图片需要多少张？", "LoRA 数据标注"),
    ("触发词应该放在 caption 的什么位置？", "LoRA 数据标注"),
    ("negative prompt 怎么写比较合适？", "二次元提示词结构"),
    ("Anima LoRA 可以配普通 SDXL 底模吗？", "角色一致性"),
    ("标注时要不要把固定背景写进去？", "角色一致性"),
    ("画风 LoRA 需要多少张图？", "LoRA 数据标注"),
    ("二次元提示词标签按什么顺序排列？", "二次元提示词结构"),
    ("用户要求换装时怎么保留角色身份？", "二次元提示词结构"),
    ("训练前要检查哪些数据问题？", "LoRA 数据标注"),
]

SEED_DOCS = [
    {
        "name": "二次元提示词结构指南",
        "source": "seed",
        "content": """二次元图像提示词按稳定顺序组织：主体与角色标签、外观特征、动作与表情、服装、镜头与构图、场景光照、画风与上色、质量词。
角色标签必须尽量原样保留，例如本机角色 LoRA 对应的触发词（角色标签 + 作品名），不要改写成别的角色名或去掉括号限定；没有安装对应 LoRA 时，不要假设模型认识这个角色。
外观特征优先写发色、发型、瞳色、瞳型、标志性装饰；动作写清姿势和视线；构图写清 close-up、upper body、full body、from side、looking at viewer；光照写清 sunset、rim light、soft lighting；画风写清 anime illustration、cel shading、detailed background。
质量词保持简短，negative 使用低质量、畸形、多余肢体、水印、文字等通用负面词；不要堆大量同义词。
如果用户要求换装或改变动作，保留角色身份标签，同时替换对应的服装与动作标签。""",
    },
    {
        "name": "角色一致性与 LoRA 使用要点",
        "source": "seed",
        "content": """角色一致性依赖三件事：正确的角色触发标签、匹配的角色 LoRA、稳定的随机种子与参数。
使用多角色 LoRA 时，正向提示词必须包含对应角色标签；没有 LoRA 时，仅靠文字标签只能近似还原，不能承诺完全一致。
LoRA 强度建议从 0.8 到 0.9 调试；过高会压过提示词、导致画面僵硬或服装固定，过低则角色特征弱。
使用 Anima 架构 LoRA 时要匹配 Anima 基座链路；不要把它直接套到普通 SDXL 底模上。
同角色批量出图建议使用固定种子序列或固定基础种子，并固定尺寸、步数、CFG 与采样器，方便比较。
数据标注时触发词放在最前面，描述人物外观、动作、场景与画面内容，不要把训练集中固定出现的背景写成必须条件。""",
    },
    {
        "name": "LoRA 数据标注与训练准备",
        "source": "seed",
        "content": """角色 LoRA 建议准备 15 到 30 张同一角色、不同角度、表情、姿势和场景的图片；画风 LoRA 建议 20 到 50 张同一画风作品；物品 LoRA 建议 15 到 30 张同一物品的多角度图片。
训练前检查：图片数量、尺寸与文件格式是否一致，每张图是否有 caption，触发词是否出现在标注中，是否有重复图片或错误标注。
自动标注可以用 WD14 或视觉模型生成初稿，但需要人工删掉随图片内容变化且不应固化的背景、动作标签，补上触发词。
训练输出应记录底模、rank、alpha、学习率、epoch、步数、数据量和最终样图；没有实际训练记录不要对外声称完成微调。
训练完成后先固定 seed 对比角色还原、服装泛化和换场景能力，再决定是否合并更多数据继续训练。""",
    },
]


def chunk_text(text: str, size: int = 420, overlap: int = 60) -> List[str]:
    text = (text or "").replace("\r\n", "\n").strip()
    if not text:
        return []
    paras = [p.strip() for p in re.split(r"\n{2,}|\n(?=#)", text) if p.strip()]
    pieces: List[str] = []
    buf = ""
    for p in paras:
        if len(buf) + len(p) + 1 <= size:
            buf = (buf + "\n" + p).strip()
        else:
            if buf:
                pieces.append(buf)
            if len(p) <= size:
                buf = p
            else:
                start = 0
                while start < len(p):
                    pieces.append(p[start:start + size])
                    start += max(1, size - overlap)
                buf = ""
    if buf:
        pieces.append(buf)
    return pieces


def tokenize(text: str) -> List[str]:
    text = (text or "").lower()
    tokens: List[str] = []
    # English/Danbooru tags and numbers
    tokens.extend(re.findall(r"[a-z0-9_]+", text))
    # Chinese character bigrams (and single chars for very short queries)
    for run in re.findall(r"[\u4e00-\u9fff]+", text):
        if len(run) == 1:
            tokens.append(run)
        else:
            tokens.extend(run[i:i + 2] for i in range(len(run) - 1))
    return [t for t in tokens if t]


def _hash_vec(tokens: List[str], dim: int = VECTOR_DIM) -> List[float]:
    vec = [0.0] * dim
    for t in tokens:
        h = int(hashlib.md5(t.encode("utf-8")).hexdigest()[:8], 16)
        vec[h % dim] += 1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [v / norm for v in vec]


def _cosine(a: List[float], b: List[float]) -> float:
    return sum(x * y for x, y in zip(a, b))


def index_document(doc_id: int, content: str) -> int:
    chunks = chunk_text(content)
    db.add_knowledge_chunks(doc_id, chunks)
    return len(chunks)


def add_document(name: str, content: str, source: str, user_id=None) -> Dict[str, Any]:
    name = (name or "").strip()[:120]
    content = (content or "").strip()
    if not name:
        raise ValueError("文档名不能为空")
    if not content:
        raise ValueError("文档内容不能为空")
    if len(content) > 200000:
        raise ValueError("文档过长（最多 200000 字符）")
    doc_id = db.add_knowledge_doc(name, content, source or "manual", user_id)
    count = index_document(doc_id, content)
    try:
        vector_store.sync_index()
    except Exception:
        pass
    return {"id": doc_id, "name": name, "source": source or "manual", "chunk_count": count}


def delete_document(doc_id: int) -> bool:
    vector_store.delete_doc(doc_id)
    return db.delete_knowledge_doc(doc_id)


def ensure_seed_documents() -> int:
    docs = db.list_knowledge_docs()
    if docs:
        return 0
    n = 0
    for d in SEED_DOCS:
        add_document(d["name"], d["content"], d["source"], None)
        n += 1
    return n


def retrieve(query: str, top_k: int = 4) -> Dict[str, Any]:
    q_tokens = tokenize(query)
    if not q_tokens:
        return {"mode": RETRIEVAL_MODE, "query": query, "hits": [], "vector_backend": "none", "dense_error": None}
    chunks = db.all_knowledge_chunks()
    if not chunks:
        return {"mode": RETRIEVAL_MODE, "query": query, "hits": [], "vector_backend": "none", "dense_error": None}
    tokenized = [tokenize(c["text"]) for c in chunks]
    lengths = [len(t) or 1 for t in tokenized]
    avgdl = sum(lengths) / len(lengths)
    N = len(chunks)
    k1, b = 1.5, 0.75
    bm25: List[float] = []
    for toks, dl in zip(tokenized, lengths):
        tf = Counter(toks)
        score = 0.0
        for term in set(q_tokens):
            df = sum(1 for t in tokenized if term in t)
            if df == 0:
                continue
            idf = math.log(1 + (N - df + 0.5) / (df + 0.5))
            f = tf.get(term, 0)
            if f:
                score += idf * f * (k1 + 1) / (f + k1 * (1 - b + b * dl / avgdl))
        bm25.append(score)
    max_bm25 = max(bm25) or 1.0
    # Dense retrieval through Chroma + BGE. If unavailable, fall back to hashed n-gram vectors.
    dense = vector_store.search(query, top_k=min(len(chunks), 20))
    dense_ok = bool(dense.get("ok")) and bool(dense.get("hits"))
    dense_scores: Dict[int, float] = {}
    if dense_ok:
        for h in dense["hits"]:
            try:
                dense_scores[int(str(h["chunk_id"]).split("_", 1)[1])] = float(h["vector"])
            except Exception:
                continue
    qvec = None if dense_ok else _hash_vec(q_tokens)
    hits = []
    for i, c in enumerate(chunks):
        if dense_ok:
            cos = dense_scores.get(int(c["id"]), 0.0)
            fused = 0.45 * (bm25[i] / max_bm25) + 0.55 * max(0.0, cos)
        else:
            cos = _cosine(qvec, _hash_vec(tokenized[i]))
            fused = 0.65 * (bm25[i] / max_bm25) + 0.35 * max(0.0, cos)
        if fused <= 0.01:
            continue
        hits.append({
            "doc_id": c["doc_id"], "doc_name": c["doc_name"], "source": c["doc_source"],
            "chunk_index": c["chunk_index"], "text": c["text"],
            "score": round(fused, 4), "bm25": round(bm25[i], 4), "vector": round(cos, 4),
        })
    hits.sort(key=lambda x: (-x["score"], x["doc_id"], x["chunk_index"]))
    return {
        "mode": HYBRID_MODE if dense_ok else RETRIEVAL_MODE,
        "query": query,
        "hits": hits[:max(1, min(10, top_k))],
        "vector_backend": "chromadb+bge" if dense_ok else "hashed-ngram-vector",
        "embedding_model": "BAAI/bge-small-zh-v1.5" if dense_ok else None,
        "dense_error": None if dense_ok else (dense.get("error") or "no dense hits"),
    }


def vector_status() -> Dict[str, Any]:
    return {"retrieval_mode": HYBRID_MODE, "fallback_mode": RETRIEVAL_MODE, **vector_store.status()}


def evaluate(top_k: int = 3) -> Dict[str, Any]:
    details = []
    recalls = []
    mrr = 0.0
    for query, expected in EVAL_CASES:
        result = retrieve(query, top_k=max(1, min(10, top_k)))
        hits = result.get("hits") or []
        rank = 0
        for i, h in enumerate(hits):
            if expected in (h.get("doc_name") or ""):
                rank = i + 1
                break
        recalls.append(1.0 if rank else 0.0)
        mrr += (1.0 / rank) if rank else 0.0
        details.append({
            "query": query, "expected_doc": expected, "hit_rank": rank,
            "top": [{"doc_name": h["doc_name"], "score": h["score"],
                     "bm25": h["bm25"], "vector": h["vector"]} for h in hits[:top_k]],
        })
    n = len(EVAL_CASES) or 1
    return {
        "mode": retrieve(EVAL_CASES[0][0], top_k=1).get("mode"),
        "top_k": top_k,
        "total": len(EVAL_CASES),
        "recall_at_k": round(sum(recalls) / n, 4),
        "mrr": round(mrr / n, 4),
        "details": details,
    }
