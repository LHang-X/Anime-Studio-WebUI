# LangChain 与 Prompt 学习笔记（Anime Studio 实现）

这份文档对应 `app/ai.py` 与网页左侧「AI 提示词」。

## 1. 本项目的调用链

```text
用户中文想法
  → ChatPromptTemplate（system + human 模板）
  → ChatOpenAI（OpenAI 兼容接口：DeepSeek / 其他）
  → StrOutputParser（AIMessage → 字符串）
  → 提取 JSON {positive, negative, tags, notes}
  → 工作台 / 任务队列 → ComfyUI
```

代码里的核心：

```python
template = ChatPromptTemplate.from_messages([
    ("system", SYSTEM_EXPAND),
    ("human", "{user_msg}"),
])
chain = template | _config_for_chain(cfg) | StrOutputParser()
raw = chain.invoke({"user_msg": user_msg})
```

概念对应：

- **ChatPromptTemplate**：把 system/human 消息模板化；`{user_msg}` 是输入变量。
- **ChatOpenAI**：OpenAI 兼容聊天模型客户端；配置 `base_url`、`api_key`、`model`、`temperature`、`max_tokens`。
- **StrOutputParser**：把 `AIMessage` 提取成普通字符串。
- **Runnable 管道 `|`**：前一个输出作为后一个输入；`invoke` 输入一个 dict，输出字符串。
- **MessagesPlaceholder**：在教练对话里插入多轮历史：`("system", ...), MessagesPlaceholder("history")`。

## 2. Prompt 的两个例子

### 提示词扩写

`SYSTEM_EXPAND` 约束模型：

1. 保留用户指定的角色、动作、服装、场景、画风；
2. 输出英文 Danbooru 风格标签；
3. negative 给通用低质量/畸形/水印等；
4. 只输出 JSON，不输出 Markdown 或解释。

为什么这样写：

- 角色名如 `aemeath (wuthering waves)` 必须原样保留，不能被模型改写成别的角色；
- 标签顺序是“主体/角色 → 外观 → 动作 → 镜头构图 → 光线场景 → 画风 → 质量词”；
- JSON 让程序能稳定取 positive/negative；但模型仍可能加代码围栏，所以 `_extract_json()` 做了兜底；
- `tags` 数组用于以后做标签筛选/统计，`notes` 用中文给用户解释改了什么。

### 提示词教练

`SYSTEM_COACH` 约束模型：

- 中文回答；
- 先结论，再给可执行修改；
- 只谈提示词结构、角色一致性、镜头、光影、画风和负面词；
- 不编造不存在的模型/功能。

教练请求用 `MessagesPlaceholder("history")` 把最近 20 条 user/assistant 历史送进去，实现多轮上下文。

## 3. 怎么自己在项目里练

1. 打开「AI 提示词」，管理员填入 Base URL、API Key、模型，点「测试连接」；
2. 输入一句中文想法，分别用「通用二次元 / 角色立绘 / 画风 / 只要标签 / 场景氛围」扩写，比较 positive；
3. 打开浏览器开发者工具 Network，看 `/api/ai/expand` 的请求/响应，确认 `engine` 字段是 `langchain` 还是回退；
4. 修改 `app/ai.py` 的 `SYSTEM_EXPAND`，增加一条自己的规则，重启服务再测；
5. 新增一种 mode：在 `MODE_HINTS` 添加说明，并在前端 `#ai-mode` 增加 `<option>`；
6. 在工作台把「提示词处理」改成「AI 扩写」，提交一张图，查看 `data/outputs/job_*/item_*.json` 里的 `ai_expansion` 字段；
7. 批量扩写时注意模型限流/超时：`expand_batch` 是串行调用，失败记录在每条结果里，不会静默丢弃。

## 4. 配置与安全

- 设置保存在 `data/ai_config.json`，不进 git；
- API 返回的设置只包含 `has_key / key_hint`，不返回完整 Key；
- 环境变量优先：`STUDIO_LLM_BASE_URL`、`STUDIO_LLM_API_KEY`、`STUDIO_LLM_MODEL`；
- 不要把 Key 写进代码、README、日志、截图或导出的 zip；
- LangChain 依赖安装在项目本地 `.deps/`，没有污染 ComfyUI 的 venv；`requirements.txt` 也列出了依赖，换机器时可正常 `pip install -r requirements.txt`。
