# Anime Studio WebUI

面向二次元出图工作室的本地 Web 控制台，建立在 **ComfyUI + ComfyUI-DeepSeek-Prompt** 之上。

当前版本：**v1.6.0（Demo：本地工作室 MVP + RAG + AI 自动化 Agent + 图片查看 + 批量次数 + 本机自检）**。

> **模型权重不进入 GitHub 仓库，也不打进发布包。** 请按下面的下载链接自行下载，放到本机 ComfyUI 对应的 models 目录。

它不重新实现推理引擎，而是把现有插件能力包装成可登录、可批量、可追踪的工作室工具：

- 本地账号 / 管理员、画师、只读角色
- 项目空间
- 批量提示词任务队列、串行执行、取消、整批或单条失败项重试
- 调用本机 ComfyUI 的 `AutoImageGenerator` 出图
- 项目图库、单张下载、任务 ZIP 导出（图片 + metadata.json + prompts.txt）
- 角色资产卡（从插件 `characters.json` 初始化，管理员可新增/修改/删除）
- 本机底模实时扫描、家族识别与推荐参数
- 审计日志
- 可选提示词本地规则扩写
- 自动底模在任务创建时解析成具体模型并记录，避免永远只写 “auto”
- 任务支持独立 seed（CSV 中提供 seed,prompt 可逐条指定）
- 图库审核状态：待审核 / 已通过 / 已淘汰，可筛选
- 账号管理：角色调整、启用/禁用、重置密码；用户可修改自己的密码
- CSV/TXT 批量导入提示词（支持 seed 列）
- 从插件 `characters.json` 同步 56 个《鸣潮》角色卡（来自 `anima_wuwa_characters_v1`）
- 任务创建时匹配角色卡并自动带出对应 LoRA/强度（写入任务记录）
- `scripts/backup.py` / `scripts/restore.py` 做 SQLite + outputs 备份与恢复
- LoRA 数据工作台：上传数据集图片、WD14 自动标注/手动改标注、触发词前缀、数据集校验、训练计划、准备训练文件、启动/查看训练任务（经插件 `/cdp/lora/*` 接口）
- 删除与管理：项目改名/删除、任务删除（含输出清理）、图库图片删除、数据集/数据集图片删除、用户删除；删除前均有确认
- **AI 提示词与 LangChain**：管理员在「AI 提示词」配置 OpenAI 兼容 API；支持中文想法 → 英文提示词扩写、逐行批量扩写、提示词教练多轮对话；工作台可选「AI 扩写」，任务 worker 自动调用 LLM 后再交给 ComfyUI
- **RAG 知识库（v1.0）**：Chroma 向量库 + BGE-small-zh-v1.5 中文 embedding + BM25 混合检索；缺依赖/模型时自动回退 BM25 + 哈希向量；扩写时返回来源引用；内置 10 题检索评测
- **AI 自动化（并入工作台）**：工作台分「手动创作 / AI 自动化」两个标签；AI 用 JSON 工具循环直接操作项目（查看项目、建任务、查/取消/重试任务、新建项目、补充知识库、扩写），默认允许直接操作，可勾选关闭后回退草稿模式
- **中英文界面**：侧栏和登录页可切换 English / 中文，语言写入 localStorage；导航、按钮、表单、状态与核心页面标签均有英文翻译，用户输入内容不翻译
- **图片查看器**：图库/任务详情点击图片放大，支持上一张/下一张、提示词与 seed、下载、Esc 关闭
- **每行生成次数**：工作台可选 1–8 次，自动生成不同种子，总数上限 30 张
- **本机检测 + 文件导入**：底模与 LoRA 默认从本机 ComfyUI 实时扫描；点「从电脑选择底模…/LoRA…」会打开系统文件选择器，选中的模型文件上传并写入 ComfyUI 对应 models 目录后自动选中，不写死任何作者机器上的模型或角色
- **本机自检**：模型页「运行环境自检」检查 ComfyUI、本机采样器/调度器、底模、LoRA、Anima 三件套、WD14；采样器/调度器从 ComfyUI `KSampler` 实际选项读取，缺失时回退本机可用值
- **LoRA 数据集 / AI 辅助标注 / 训练自检**：数据集卡片总览、封面图、图片查看器；标注来源可选自动 / WD14 / 视觉 API / 模板；训练前可跑「训练环境自检」
- 高级：管理员可创建 API Token（Bearer / X-API-Key），外部脚本可批量提交任务、轮询、下载图片、调用 RAG/Agent；提供 `scripts/automation_example.py`（入口 `/api/tokens`，不占侧栏）

> 下载/安装前请先阅读 [BEFORE_DOWNLOAD.md](BEFORE_DOWNLOAD.md)：安装器会创建虚拟环境、安装依赖，并在缺少插件时复制插件。

## 模型下载与放置（模型不进仓库）

本仓库**不包含任何模型权重**。使用 Anima 链路时，请从官方仓库下载以下文件，自己放进 ComfyUI 对应目录：

官方 Anima 仓库（`circlestone-labs/Anima`，License 以模型页为准）：

```text
https://huggingface.co/circlestone-labs/Anima/tree/main/split_files
```

| 文件 | 下载地址 | 放到 |
|---|---|---|
| `anima-base-v1.0.safetensors` | [diffusion_models](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/diffusion_models/anima-base-v1.0.safetensors) | `ComfyUI/models/diffusion_models/` |
| `qwen_3_06b_base.safetensors` | [text_encoders](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/text_encoders/qwen_3_06b_base.safetensors) | `ComfyUI/models/text_encoders/` |
| `qwen_image_vae.safetensors` | [vae](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/vae/qwen_image_vae.safetensors) | `ComfyUI/models/vae/` |

示例（自行安装 `huggingface_hub` 后）：

```powershell
huggingface-cli download circlestone-labs/Anima `
  --include "split_files/diffusion_models/anima-base-v1.0.safetensors" `
  --local-dir .\models_anima
```

下载后把 `anima-base-v1.0.safetensors` 等文件放进对应目录，重启 ComfyUI，再到 Studio「模型」页点「运行环境自检」。

### LoRA

`anima_wuwa_characters_v1.safetensors` 是作者本机自用的 LoRA，**没有公开下载链接，也不随仓库分发**。其他人请：

- 使用自己训练或有权使用的 LoRA，放到 `ComfyUI/models/loras/`；或
- 不使用 LoRA，在 Studio 里选 `none`；
- Anima 底模与 Qwen/VAE 官方文件可以公开下载；角色 LoRA 不包含在内。

## 架构

```text
浏览器（web/ 静态前端）
  ↕
Anime Studio WebUI（FastAPI + SQLite + 单线程任务队列）
  ├─ 登录/角色/项目/审计
  ├─ 角色卡/模型列表
  ├─ 任务队列 → ComfyUI /prompt、/history、/view
  └─ 输出图片与 metadata
        ↓
ComfyUI + ComfyUI-DeepSeek-Prompt 插件 + 本机 GPU
```

## 前置条件

1. 已安装并运行 ComfyUI；
2. ComfyUI 中已安装 `ComfyUI-DeepSeek-Prompt` 插件（提供 `AutoImageGenerator`）；
3. `ComfyUI/models/checkpoints` 至少有一个本地底模；
4. Python 3.9+，安装 `requirements.txt` 中的依赖（FastAPI、Uvicorn、requests）。

本项目不内置任何模型、LoRA 或 API Key，也不会自动下载底模。

## 启动

### 一键检测与集成（推荐）

安装脚本会按顺序检测本机 ComfyUI（参数、`COMFYUI_ROOT`、常见目录、`runtime/`、`vendor/`），**优先使用已有 ComfyUI，不覆盖、不删除已有模型/其他插件**：

```powershell
# 已有 ComfyUI：只检测，不写入配置
powershell -ExecutionPolicy Bypass -File .\install.ps1 -CheckOnly `
  -ComfyUI "D:\ComfyUI\ComfyUI-master"

# 正式安装：检测 ComfyUI、补齐插件到 custom_nodes、创建 Studio 独立的 .venv、装依赖、写 .studio.json
powershell -ExecutionPolicy Bypass -File .\install.ps1 `
  -ComfyUI "D:\ComfyUI\ComfyUI-master" `
  -PluginDir "D:\GitHub\ComfyUI-DeepSeek-Prompt"

# 没有 ComfyUI 时才下载官方 Windows Portable（大文件，需要 7-Zip；模型仍需自行准备）
powershell -ExecutionPolicy Bypass -File .\install.ps1 -DownloadComfyUI
```

- 已有 ComfyUI：不会覆盖，只检测并复用；
- 插件：`custom_nodes` 中已有则跳过，`-UpdatePlugin` 才更新；没有才从 `vendor/` 或同级目录复制；
- ComfyUI 没有模型：不会偷偷下载，Studio 会提示无底模；
- 安装完成后，`start.ps1` 会自动读取 `.studio.json`，自动检测/启动 ComfyUI，再启动 Studio。

### 干净发布包

```powershell
powershell -ExecutionPolicy Bypass -File .\package.ps1
```

输出 `dist/Anime-Studio-WebUI-v<版本>-clean.zip`。打包时会**主动排除**：

- `data/`：本机管理员/用户、任务历史、生成图片、数据集、LoRA 训练准备目录；
- `backups/`、`.studio.json`、`.deps/`、`.venv/`、`runtime/`、测试输出、日志；
- API Key 配置 `ai_config.json`；
- 插件里的 `webui_outputs/`、模型文件、私有 LoRA 备份。

因此发布包是干净的源码 + 安装器 + 清理过的插件源；**本机 `data/` 不会被删除，可以继续使用**。

```powershell
# 例：使用现有 ComfyUI 的 Python 环境
powershell -ExecutionPolicy Bypass -File .\start.ps1 `
  -Python "D:\ComfyUI\venv\Scripts\python.exe" `
  -Comfy "http://127.0.0.1:8188" `
  -PluginDir "D:\GitHub\ComfyUI-DeepSeek-Prompt"
```

也可以设置环境变量后运行：

```powershell
$env:STUDIO_COMFYUI_URL = "http://127.0.0.1:8188"
$env:STUDIO_DATA_DIR = ".\data"
python -m uvicorn app.main:app --host 127.0.0.1 --port 8200
```

打开 `http://127.0.0.1:8200`：

- 首次使用：创建管理员；
- 之后由管理员在「用户管理」里添加 artist / viewer；
- 默认只监听 `127.0.0.1`，不需要云服务器；
- 只有需要局域网共享时才将 `STUDIO_HOST` 设为 `0.0.0.0`，并自行加防火墙与反向代理。

## 数据与安全

- 所有账号、任务、图片都在本机 `data/`；
- 密码使用 PBKDF2-SHA256 哈希；
- 会话 cookie 为 HTTP-only + SameSite=Lax；
- 本机运行默认无 HTTPS；公网部署必须加反向代理和 HTTPS；
- 不要把 `data/` 上传到 GitHub；
- 如果要让非本机用户访问，只暴露 WebUI，不要把 ComfyUI 的 8188 直接开到公网。

## API（高级，可选）

自动化认证：

```text
Authorization: Bearer <API_TOKEN>
# 或 X-API-Key: <API_TOKEN>
```

- 管理员在页面「API」创建/撤销 Token；Token 只显示一次，数据库仅存 SHA-256 哈希
- 主要接口：
  - `POST /api/jobs`（支持 `repeat`，返回 `job_id`）
  - `GET /api/jobs/{id}`（item 含 `image_url`）
  - `POST /api/knowledge/search`、`POST /api/agent/run`、`POST /api/agent/runs/{id}/enqueue`
- 示例：`python scripts/automation_example.py --token st_xxx --project-id 1 --prompt "樱花树下的动漫少女" --repeat 2`

启动后访问 `http://127.0.0.1:8200/api/docs` 查看 OpenAPI。

主要接口：

- `GET /api/health`
- `POST /api/auth/setup` / `POST /api/auth/login` / `POST /api/auth/logout`
- `GET/POST /api/projects`
- `GET /api/models`
- `GET/POST /api/characters`
- `GET/POST /api/jobs`
- `GET /api/jobs/{id}`、`POST /api/jobs/{id}/cancel`、`POST /api/jobs/{id}/retry`
- `GET /api/jobs/{id}/export`
- `GET /api/gallery`
- `GET /api/items/{item_id}/image`
- `GET/POST /api/users`
- `GET /api/audit`

## 当前边界

这是 **工作室 WebUI MVP**，不是 Fooocus 级产品：

- 单 worker、SQLite；面向单 GPU / 小工作室，不是高并发集群；
- 没有 SSO、计费、云存储、多 GPU 调度；
- 没有模型下载/管理；模型由用户本机 ComfyUI 目录提供；
- 没有视频、3D；
- 依赖 `AutoImageGenerator` 节点存在，若插件未安装任务会明确失败（不是静默空图）；
- 大规模公开多租户需要后续单独的部署与服务化改造。

## 测试

```powershell
python -m unittest discover -s tests -v
```

单测覆盖密码哈希、模型家族/自动选择、任务输入协议、批量任务和种子策略。完整端到端验证需要 ComfyUI 运行并至少有一个本地底模。

备份：

```powershell
python scripts\backup.py
# 恢复前先停止 WebUI；恢复会替换 data（务必先备份当前数据）
python scripts\restore.py backups\anime-studio-backup-YYYYmmdd-HHMMSS.zip --force
```

## LoRA 数据标注与训练

左侧「LoRA 数据」：

1. 新建数据集，选择角色/画风/物品、主题名、触发词、训练底模；
2. 上传图片：点击「选择图片」或直接把 PNG/JPG/WEBP **拖进上传区域**（支持多张、显示上传进度），图片保存在 `data/datasets/ds_<id>/images`；
3. 「自动标注」/「自动标注全部」调用插件 `/cdp/caption`（默认本地 WD14）；
4. 可直接改标注并保存，触发词会自动加到标注开头，同时写入同名 `.txt`；
5. 「校验数据集」检查数量、缺失标注、缺失触发词；
6. 「生成训练计划」「准备训练文件」「开始训练」「刷新训练状态」调用插件的 `/cdp/lora/plan|prepare|start|job`，生成配置和启动脚本；实际训练需要本机 sd-scripts 环境。

Studio 与 ComfyUI/插件需在同一台机器上（数据集路径会传给插件）。

## AI 提示词与 LangChain

左侧「AI 提示词」：

- 管理员填 Base URL、API Key、模型、temperature、max_tokens；
- Key 只保存在本机 `data/ai_config.json`，接口不回显；也可用 `STUDIO_LLM_BASE_URL / STUDIO_LLM_API_KEY / STUDIO_LLM_MODEL`；
- 默认走 LangChain：`ChatPromptTemplate | ChatOpenAI | StrOutputParser`；未安装 LangChain 时自动回退到 OpenAI 兼容直连；
- 「提示词工作台」把中文想法扩写成 positive/negative/tags，可复制或一键填入工作台；
- 「逐行批量扩写」一次处理多行想法；
- 「提示词教练」支持多轮对话；
- 工作台的「提示词处理」可选：不扩写 / 插件本地规则扩写 / AI 扩写（使用已配置 LLM）；
- 工作台内「✨ AI 优化并补充提示词」：一键扩写当前所有行，成功后自动切到「不扩写」避免重复调用；配置了 AI 时默认自动选择 AI 模式；支持追加常用风格词预设；
- 详细学习笔记见 [docs/LANGCHAIN_PROMPTS.md](docs/LANGCHAIN_PROMPTS.md)。

本机安装 LangChain 到项目本地目录（避免污染 ComfyUI venv）：

```powershell
D:\ComfyUI\venv\Scripts\python.exe -m pip install --target .deps langchain-core langchain-openai
```

### 启用 Chroma + BGE 语义向量

```powershell
# 已有 ComfyUI Python（含 torch/transformers）时，把 Chroma 装到项目隔离目录；或直接运行安装脚本
powershell -ExecutionPolicy Bypass -File .\install.ps1 -InstallVector
python scripts\download_embedding.py
```

- 向量库路径：`data/chroma`（collection `knowledge_bge_small_zh_v1`）
- 中文 embedding：`BAAI/bge-small-zh-v1.5`，512 维，首次需下载约 95MB，放在 `data/models/embeddings/bge-small-zh-v1.5`
- 依赖：`requirements.txt` 的 chromadb + `requirements-vector.txt` 的 transformers/torch
- 没有安装或下载模型时，Studio 自动回退到 BM25 + 哈希向量，页面会显示回退状态
- 模型文件、向量库和 `data/` 都不会进入发布包；新机器需要重新下载模型并重建索引（索引可由 SQLite 文档重新生成）
- 检索评测：`GET /api/knowledge/evaluate?top_k=3`（10 题自建评测，非公开 held-out 基准）

## RAG 知识库与 AI 自动化

- 左侧「知识库」：只负责文档管理（查看内置 3 篇参考文档、上传 `.md/.txt`、粘贴内容、删除）；检索测试/eval/reindex 调试入口已从产品界面移除，RAG 在扩写与 Agent 中自动生效。
- 左侧「工作台」→「AI 自动化」：输入目标并选项目，Agent 按 JSON 工具循环调用 `search_knowledge / inspect_workspace / expand_prompt / list_jobs / get_job_status / create_job / cancel_job / retry_job / create_project / add_knowledge / finish`；每步 trace 可查看。
- 默认允许 AI 直接操作项目；关闭勾选后只能生成草稿，create/cancel/retry 会被拒绝。
- 检索/eval/reindex 接口仍保留供 API 与调试：`/api/knowledge/search`、`/api/knowledge/evaluate`、`/api/knowledge/reindex`。
- 实现说明、公式、边界与面试问答见 [docs/RAG_AGENT.md](docs/RAG_AGENT.md)。

## 路线

- P1：任务批次 CSV/JSON 导入、seed 矩阵、导出样式
- P1：角色/风格版本快照、预览图
- P2：多 worker、队列服务、Docker、反向代理示例
- P2：可选的团队级 API Key 管理（服务端加密，不入仓库）
- P3：计费/配额/SSO 等企业功能
