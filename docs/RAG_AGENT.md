# RAG 与 Agent 实现说明（Anime Studio v0.9）

## 1. RAG 链路

```text
文档（标题 + Markdown/TXT）
  → 分块：按段落合并，单块约 420 字，超出时按 60 字重叠滑窗
  → 分词：英文/标签单词 + 中文二元组
  → 索引：knowledge_docs + knowledge_chunks
  → 查询（v1.0 混合检索）：
      BM25（k1=1.5, b=0.75）字面匹配
      + BGE-small-zh-v1.5 embedding（512 维）× Chroma HNSW 余弦检索
      → 0.45 × 归一化 BM25 + 0.55 × 向量相似度
      → Top K 片段 + 来源引用
  → 注入 Prompt 扩写的 user 消息，要求以用户要求优先
  → /api/ai/expand 返回 sources（文档名、chunk、分数、片段）
```

代码位置：`app/rag.py`、`app/embeddings.py`、`app/vector_store.py`、`app/ai.py` 的 `expand_prompt(..., use_rag=True)`。

诚实边界：

- 默认使用真实的 Chroma 持久化向量库 + BGE-small-zh-v1.5（中文、512 维、约 95MB）；模型文件不随发布包分发，需按 README 下载；
- 如果 Chroma/transformers/torch 或模型缺失，会自动回退到 BM25 + 512 维哈希 n-gram 向量；回退模式在页面和 API 中会明确显示；
- 10 题评测集是为本项目文档内建的小评测，Recall@3 / MRR 偏乐观，不是公开 held-out benchmark；
- 没有独立 rerank 模型；混合分数是手工权重，不是学习排序；
- Chroma 单机本地持久化，不是分布式 Milvus；
- 可用 `STUDIO_VECTOR_DB_DIR`、`STUDIO_EMBEDDING_DIR` 修改向量库/模型路径。

### API

- `GET /api/knowledge`
- `POST /api/knowledge` `{name, content, source}`
- `DELETE /api/knowledge/{doc_id}`
- `POST /api/knowledge/search` `{query, top_k}`
- `GET /api/knowledge/evaluate?top_k=3`
- `POST /api/knowledge/reindex`

### 在扩写中使用

```json
POST /api/ai/expand
{"idea": "樱花树下的动漫少女", "mode": "character", "use_rag": true}
```

返回多了：

```json
{
  "sources": [{"doc_id": 2, "doc_name": "角色一致性与 LoRA 使用要点", "chunk_index": 0, "score": 0.77, "text": "..."}],
  "retrieval_mode": "bm25+bge-small-zh-v1.5+chromadb"
}
```

工作台的「AI 优化并补充」和任务 worker 的 AI 扩写默认启用 RAG。

## 2. Agent 链路

浏览器 → `POST /api/agent/run` → `app/agent.py`

Agent 用一个严格的 JSON ReAct 循环：

```json
{"thought": "先检索角色与提示词规范", "action": "search_knowledge", "args": {"query": "角色一致性 樱花"}}
```

Python 执行工具，把 observation 追加回对话，再让模型决定下一步。最多 6 步（可传 1–10）。

### 工具

| 工具 | 作用 |
|---|---|
| `search_knowledge` | 调用 RAG 检索知识库片段 |
| `inspect_workspace` | 读取项目、可用底模、自动底模、LoRA、角色、AI 配置 |
| `expand_prompt` | 调用提示词工程师扩写（默认带 RAG） |
| `propose_job` | 生成任务草稿，**不入队** |
| `finish` | 结束并给用户中文总结 |

### 人工确认

默认「允许 AI 直接操作项目」：Agent 可调用 create_job / cancel_job / retry_job / create_project / add_knowledge 直接操作；关闭该勾选时只生成 `agent_runs.draft_json`，由用户点击「提交草稿到任务队列」才会调用：

```text
POST /api/agent/runs/{id}/enqueue
  → 校验项目、解析 auto 底模、匹配角色卡 LoRA
  → jobs.create_job(...)
  → 写入 from_agent_run=run_id
```

这样避免 LLM 随手触发 GPU 任务，也方便面试讲“human-in-the-loop”。目前没有让 Agent 自己轮询出图结果或自动修改已有任务，属于有边界的任务规划 Agent，不是无限自治 Agent。

### 数据表

- `agent_runs(id, goal, project_id, status, trace_json, draft_json, final_text, created_by, created_at)`
- 状态：`completed / max_steps / failed / enqueued`

### API

- `POST /api/agent/run` `{goal, project_id?, max_steps?}`
- `GET /api/agent/runs`
- `GET /api/agent/runs/{id}`
- `GET /api/agent/runs/{id}` 详情包含 `trace` 与 `draft`
- `DELETE /api/agent/runs/{id}`
- `POST /api/agent/runs/{id}/enqueue`

## 3. 面试可讲的问题

1. **RAG 怎么做的？**
   - 文档分块 → BGE-small-zh-v1.5 生成 512 维 embedding → Chroma 持久化 HNSW 索引；
   - 查询时 BM25 字面召回 + Chroma 语义召回按 0.45/0.55 融合；
   - 依赖/模型缺失时自动回退哈希向量，并在响应中标记 retrieval_mode。
2. **BM25 和向量分数怎么融合？**
   - BM25 按最大分数归一，BGE 余弦相似度在 [0,1]，按 0.45/0.55 加权；
   - 没有做学习排序；10 题评测是自建小集，不能当公开基准。
3. **Agent 为什么用 JSON ReAct 而不是 function calling？**
   - 兼容任意 OpenAI 兼容模型，不依赖特定供应商的工具调用格式；
   - 代价是依赖模型输出 JSON 的稳定性，代码里有解析失败重试与最大步数保护；
   - 下一步可切换为原生 tool calling 并保留同样的工具层。
4. **Agent 安全边界？**
   - 工具白名单、最多 6 步、草稿人工确认、入队前校验项目/底模/参数；
   - 不自动删除、不自动训练、不自动覆盖模型。
5. **你实际测了什么？**
   - 12 个单元测试；mock LLM 下 RAG 返回引用、Agent 三步完成（检索→草稿→结束）、草稿入队并清理；
   - 无头 Edge 验证知识库页面、检索结果、Agent trace 与草稿按钮；
   - 真实 LLM 凭据验证仍需自己完成。
