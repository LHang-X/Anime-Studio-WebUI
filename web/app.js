/* Anime Studio WebUI frontend - vanilla JS, no build step. */
const state = {
  lang: (localStorage.getItem("studio_lang") === "en" ? "en" : "zh"),
  me: null,
  projects: [],
  models: [],
  loras: [],
  autoModel: null,
  selectedJob: null,
  view: "dashboard",
  galleryReview: "",
  csvSeeds: null,
  selectedDataset: null,
  datasetPlan: null,
  aiChat: [],
  aiResult: null,
  agentRun: null,
  knowledgeHits: null,
  newToken: null,
  viewer: { items: [], index: 0 },
  pollTimer: null,
  toastTimer: null,
};
const $ = (s) => document.querySelector(s);
const $$ = (s) => Array.from(document.querySelectorAll(s));
const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const STATUS = {
  queued: "排队中", running: "生成中", completed: "已完成", completed_with_errors: "部分失败",
  failed: "失败", canceled: "已取消", pending: "等待", done: "完成", deleted: "已删除",
};
const BADGE = { queued: "", running: "run", completed: "ok", completed_with_errors: "warn", failed: "err", canceled: "", pending: "", done: "ok" };
const TITLES = { dashboard: "工作台", ai: "AI 设置", knowledge: "知识库", agent: "AI 自动化", api: "API 自动化", jobs: "任务队列", gallery: "图库", characters: "角色库", models: "模型", datasets: "LoRA 数据", users: "用户管理", audit: "审计日志" };
const TITLES_EN = { dashboard: "Dashboard", ai: "AI Settings", knowledge: "Knowledge Base", agent: "AI Automation", api: "API Automation", jobs: "Job Queue", gallery: "Gallery", characters: "Characters", models: "Models", datasets: "LoRA Data", users: "Users", audit: "Audit Log" };
const SUBS_ZH = {
  dashboard: "批量提示词、串行队列、项目与模型状态",
  ai: "LLM API 设置与提示词教练",
  knowledge: "RAG 检索：提示词、角色、LoRA 知识文档",
  agent: "Agent 规划：检索知识 → 扩写 → 生成任务草稿（人工确认后入队）",
  api: "API Token 管理、curl 示例与自动化脚本",
  jobs: "查看进度、重试失败项、导出图片与元数据",
  gallery: "已生成图片与生成参数",
  characters: "角色身份卡与 LoRA 映射；缺失资源时由插件自动降级",
  models: "实时读取本机 ComfyUI 可用底模，不内置任何模型",
  datasets: "上传图片 → 自动/手动标注 → 校验 → 训练计划 → 准备文件 → 启动训练",
  users: "创建工作室成员并分配角色",
  audit: "谁在什么时间做了什么",
};
const SUBS_EN = {
  dashboard: "Batch prompts, serial queue, projects and model status",
  ai: "LLM API settings and prompt coach",
  knowledge: "RAG retrieval for prompts, characters and LoRA docs",
  agent: "Agent planning: retrieve → expand → draft job (human confirms before queue)",
  api: "API token management, curl examples and automation",
  jobs: "Track progress, retry failed items, export images and metadata",
  gallery: "Generated images and their parameters",
  characters: "Character cards and LoRA mapping; degrades gracefully when assets are missing",
  models: "Live scan of local ComfyUI checkpoints; no bundled models",
  datasets: "Upload → auto/manual caption → validate → plan → prepare → train",
  users: "Create studio members and assign roles",
  audit: "Who did what and when",
};
const EN = {
  "工作台": "Dashboard", "AI 提示词": "AI Settings", "AI 设置": "AI Settings", "知识库": "Knowledge Base", "AI Agent": "AI Agent",
  "任务队列": "Job Queue", "图库": "Gallery", "角色库": "Characters", "模型": "Models", "LoRA 数据": "LoRA Data",
  "用户管理": "Users", "审计日志": "Audit Log", "修改密码": "Change Password", "退出登录": "Sign Out",
  "二次元工作室": "Anime Studio", "管理员": "Admin", "画师": "Artist", "只读": "Viewer",
  "二次元出图工作室控制台 · 本地优先": "Anime Studio · Local-first control console",
  "首次使用：创建管理员": "First Run: Create Admin", "用户名": "Username",
  "密码（至少 6 位）": "Password (min 6 chars)", "确认密码": "Confirm Password",
  "创建管理员并进入": "Create Admin & Enter", "账号与密码只保存在本机 SQLite，不会上传。": "Accounts and passwords stay in local SQLite; nothing is uploaded.",
  "登录工作室": "Sign In to Studio", "密码": "Password", "登录": "Sign In",
  "首次启动先创建管理员；之后的新账号由管理员在「用户管理」里添加。": "First launch: create the admin account. Later accounts are added by an admin under Users.",
  "还没有账号？首次启动请先创建管理员。": "No account yet? Create the admin on first launch.",
  "无法访问 WebUI 服务": "WebUI service unreachable",
  "项目": "Projects", "任务总数": "Total Jobs", "排队/进行中": "Queued / Running", "已生成图片": "Generated Images",
  "新建批量任务": "New Batch Job", "二次元 · 单 GPU 串行": "Anime · single GPU serial",
  "任务名称": "Job Name", "二次元批量出图": "Anime batch",
  "提示词（每行一条，最多 30 条）": "Prompts (one per line, up to 30)",
  "支持中文/英文；角色名可直接写，插件会自动匹配角色卡。": "Chinese/English supported; character names auto-match character cards.",
  "导入 CSV/TXT": "Import CSV/TXT", "底模": "Checkpoint", "尺寸预设": "Size Preset",
  "横图 1216×832（推荐）": "Landscape 1216×832 (recommended)", "竖图 832×1216": "Portrait 832×1216",
  "方图 1024×1024": "Square 1024×1024", "小图 768×768": "Small 768×768", "SD1.5 竖图 512×768": "SD1.5 portrait 512×768",
  "宽": "Width", "高": "Height", "步数": "Steps", "采样器": "Sampler", "调度器": "Scheduler",
  "LoRA 强度": "LoRA Strength", "种子策略": "Seed Mode", "每次随机": "Random each run",
  "固定序列（base + 序号）": "Fixed sequence (base + index)", "基础种子": "Base Seed",
  "启用高清修复": "Enable Hires Fix", "放大倍率": "Hires Scale", "重绘强度": "Denoise Strength",
  "提示词处理（减少重复动作：配置 AI 后默认自动优化）": "Prompt Processing (AI auto-optimize by default once configured)",
  "不扩写（直接使用原文）": "No expansion (use as-is)",
  "插件本地规则扩写（不调用 API Key）": "Plugin local rules (no API key)",
  "AI 自动扩写并补充（提交时后台执行）": "AI auto-expand & enrich (worker on submit)",
  "AI 自动扩写并补充（提交时后台执行，尚未配置）": "AI auto-expand & enrich (not configured yet)",
  "AI 优化并补充提示词": "AI Optimize & Enrich", "追加风格词…": "Add style tags…",
  "日系赛璐璐": "Anime cel-shading", "厚涂插画": "Thick-paint illustration", "赛博朋克": "Cyberpunk", "柔和逆光": "Soft backlight",
  "追加到每行": "Append to each line", "AI 已配置，可一键优化当前提示词": "AI configured; one-click optimization ready",
  "AI 未配置：可先到「AI 提示词」填 Key，或使用插件本地扩写": "AI not configured: add a key in AI Prompts or use plugin-local expansion",
  "加入队列并出图": "Add to Queue & Generate", "填入示例": "Fill Example", "最近任务": "Recent Jobs",
  "全部任务": "All Jobs", "查看": "View", "删除": "Delete", "导出": "Export", "重试": "Retry", "取消": "Cancel",
  "删除当前项目": "Delete Current Project", "删除任务": "Delete Job", "删除失败项": "Retry Failed",
  "重试这一条": "Retry item", "重试失败项": "Retry failed items", "取消任务": "Cancel Job", "导出 ZIP": "Export ZIP",
  "全部审核状态": "All review states", "待审核": "Pending review", "已通过": "Approved", "已淘汰": "Rejected",
  "通过": "Approve", "淘汰": "Reject", "下载": "Download", "刷新": "Refresh", "项目图库": "Project Gallery",
  "还没有生成图片。去工作台创建一个任务。": "No generated images yet. Create a job in Dashboard.",
  "添加角色卡": "Add Character Card", "名称": "Name", "别名（逗号分隔）": "Aliases (comma-separated)",
  "LoRA 文件": "LoRA file", "底模家族": "Base family", "自动": "Auto", "角色提示词": "Character prompt",
  "删除角色卡": "Delete", "从插件同步角色库": "Sync from Plugin", "别名": "Aliases", "家族": "Family",
  "推荐": "Recommended", "自动首选": "Auto preferred", "本机底模": "Local Checkpoints", "重新扫描": "Rescan",
  "LoRA 资产": "LoRA Assets", "未检测到底模。请安装任意本地 checkpoint 后重启 ComfyUI 再刷新。": "No checkpoint found. Install one in ComfyUI and refresh.",
  "未检测到 LoRA；不影响基础出图。": "No LoRA found; base generation still works.",
  "排队中": "Queued", "生成中": "Generating", "已完成": "Completed", "部分失败": "Partial failure", "失败": "Failed",
  "已取消": "Canceled", "等待": "Pending", "完成": "Done", "已删除": "Deleted",
  "LoRA 数据集": "LoRA Datasets", "新建数据集": "New Dataset", "训练方向": "Training Type", "角色": "Character",
  "画风": "Style", "物品": "Object", "主题名": "Subject", "触发词": "Trigger Word", "训练底模": "Training Base",
  "补充说明（可选）": "Notes (optional)", "创建数据集": "Create Dataset", "方向": "Type", "图片": "Images",
  "标注": "Captions", "打开": "Open", "可多选图片；标注后可自动生成 caption 文件": "Select multiple images; captions are written after annotation",
  "上传图片": "Upload Images", "拖拽图片到这里": "Drag images here", "或": "or", "选择图片": "Choose Images",
  "支持 PNG / JPG / WEBP，可一次多张，单张不超过 30MB": "PNG/JPG/WEBP, multiple files, up to 30MB each",
  "保存设置": "Save Settings", "自动标注全部（WD14）": "Auto-caption all (WD14)", "校验数据集": "Validate Dataset",
  "生成训练计划": "Create Training Plan", "准备训练文件": "Prepare Training Files", "开始训练": "Start Training",
  "刷新训练状态": "Refresh Training Status", "保存标注": "Save Caption", "自动标注": "Auto-caption", "删除图片": "Delete Image",
  "删除数据集": "Delete Dataset", "还没有图片，先上传 15–30 张同一角色/主体的图片。": "No images yet. Upload 15–30 images of the same character/subject.",
  "输入标注，触发词会自动加在前面": "Caption; trigger word is prepended automatically",
  "AI API 设置": "AI API Settings", "已配置": "Configured", "未配置 API": "API Not Configured",
  "测试连接": "Test Connection", "清除已存 Key": "Clear Saved Key",
  "只有管理员可以修改 Key；当前角色只读展示。": "Only admins can change the key; current role is read-only.",
  "LangChain 与 Prompt 学习要点": "LangChain & Prompt Notes", "提示词工作台": "Prompt Workbench",
  "中文想法（每行一条；批量时会逐条扩写）": "Chinese ideas (one per line; batch expands each line)",
  "扩写模式": "Expansion Mode", "通用二次元": "General Anime", "角色立绘": "Character Portrait",
  "只要标签": "Tags Only", "场景氛围": "Scene Mood", "语言偏好": "Language", "英文标签优先": "English tags first",
  "中文说明": "Chinese notes", "额外要求（可选）": "Extra Requirements (optional)",
  "使用知识库检索（RAG）：先检索提示词/角色文档再扩写": "Use knowledge base (RAG): retrieve docs before expansion",
  "AI 扩写": "AI Expand", "逐行批量扩写": "Batch Expand Lines", "提示词教练": "Prompt Coach", "清空对话": "Clear Chat",
  "发送": "Send", "扩写引擎": "Engine", "说明": "Notes", "无": "None", "正向提示词": "Positive Prompt",
  "负向提示词": "Negative Prompt", "复制正向": "Copy Positive", "填入工作台": "Send to Workbench", "RAG 来源": "RAG Sources",
  "输入一句中文想法，让模型转成可出图的英文标签与负面词。": "Enter an idea to turn it into English tags and a negative prompt.",
  "正在扩写": "Expanding…", "知识库文档": "Knowledge Documents", "检索测试": "Retrieval Test", "查询": "Query",
  "检索": "Search", "返回 BM25 与向量混合分数最高的片段": "Top chunks by BM25 + vector hybrid score",
  "运行检索评测（10 题）": "Run Retrieval Eval (10 questions)", "重建向量索引": "Rebuild Vector Index",
  "知识库为空。首次启动会内置 3 篇提示词/LoRA 参考文档。": "Knowledge base is empty. Three reference docs are seeded on first launch.",
  "添加文档": "Add Document", "标题": "Title", "例如：角色出图规范": "e.g. character art guidelines",
  "内容（支持粘贴 Markdown/TXT，或上传 .md/.txt）": "Content (paste Markdown/TXT or upload .md/.txt)",
  "上传 .md / .txt": "Upload .md / .txt", "添加到知识库": "Add to Knowledge Base",
  "没有命中，先添加文档或换关键词。": "No hits; add docs or try another query.", "输入问题测试检索结果与来源。": "Enter a query to test retrieval and sources.",
  "RAG 流程说明": "RAG Pipeline Notes", "AI Agent 工作流": "AI Agent Workflow", "目标": "Goal", "项目": "Project",
  "最大步数": "Max Steps", "运行 Agent": "Run Agent", "运行历史": "Run History", "还没有 Agent 运行记录。": "No agent runs yet.",
  "输入一个目标，例如：设计一组樱花树下、不同表情的横图提示词。": "Enter a goal, e.g. design a set of cherry-blossom landscape prompts for Yangyang.",
  "步骤": "Steps", "最终回答": "Final Answer", "任务草稿（需确认）": "Draft Job (needs confirmation)",
  "任务名": "Job Name", "提交草稿到任务队列": "Submit Draft to Queue", "已提交": "Submitted",
  "查看 observation": "View observation", "参数": "Args", "工作室成员": "Studio Members", "添加成员": "Add Member",
  "启用": "Active", "已禁用": "Disabled", "禁用": "Disable", "重置密码": "Reset Password",
  "时间": "Time", "用户": "User", "动作": "Action", "对象": "Target", "详情": "Details",
  "登录成功": "Signed in", "已退出登录": "Signed out", "密码已修改，请重新登录": "Password changed; please sign in again.",
  "没有任务": "No jobs", "暂无任务。回到工作台创建第一批。": "No jobs yet. Create the first batch in Dashboard.",
  "暂无任务。回到工作台创建第一批。": "No jobs yet. Create the first batch in Dashboard.",
  "AI 未配置：请先到「AI 提示词」填 Base URL、Key 和模型": "AI not configured: fill Base URL, key and model in AI Prompts first.",
  "任务队列": "Job Queue", "模型": "Models", "角色库": "Characters", "图库": "Gallery",
  "分块": "Chunks", "来源": "Source", "文档": "Docs",
  "LoRA 数据标注与训练准备": "LoRA Dataset Annotation & Training Prep",
  "角色一致性与 LoRA 使用要点": "Character Consistency & LoRA Tips",
  "二次元提示词结构指南": "Anime Prompt Structure Guide",
  "文档分块（420 字 / 60 重叠）→ 分词 → BM25 + BGE/Chroma 混合检索 → Top K → 注入 Prompt 并返回引用；缺少向量依赖时回退哈希向量。": "Chunking (420 chars / 60 overlap) → tokenize → BM25 + BGE/Chroma hybrid retrieval → top-k → inject context with citations; falls back to hashed vectors when Chroma/BGE is unavailable.",
};
const EN_DYNAMIC = [
  [/^自动（未检测到底模）$/, "Auto (no checkpoint)"],
  [/^自动（(.+)）$/, "Auto ($1)"],
  [/^(\d+) 个角色$/, "$1 characters"],
  [/^(\d+) 个数据集$/, "$1 datasets"],
  [/^(\d+) 人$/, "$1 users"],
  [/^(\d+) 条$/, "$1 entries"],
  [/^(\d+) 篇$/, "$1 docs"],
  [/^(\d+) 张$/, "$1 images"],
  [/^(\d+)\/(\d+) 已标注$/, "$1/$2 captioned"],
  [/^ComfyUI 已连接 · (.+)$/, "ComfyUI connected · $1"],
  [/^ComfyUI 未连接：(.+)$/, "ComfyUI disconnected: $1"],
  [/^ComfyUI 在线$/, "ComfyUI online"], [/^ComfyUI 未连接$/, "ComfyUI disconnected"],
  [/^服务异常$/, "Service error"],
  [/^已连接 · (.+)$/, "Connected · $1"],
  [/^(\d+) 篇 · (.+)$/, "$1 docs · $2"],
  [/^RAG 检索：(.+)。向量库：Chroma 已连接 · collection (.+) · 向量数 (\d+)；embedding：(.+)。$/, "RAG retrieval: $1. Vector store: Chroma connected · collection $2 · $3 vectors; embedding: $4."],
  [/^RAG 检索：(.+)。向量库：Chroma 不可用 · collection (.+) · 向量数 (\d+)；embedding：(.+?)（未就绪，当前自动回退 BM25 \+ 哈希向量）。$/, "RAG retrieval: $1. Vector store: Chroma unavailable · collection $2 · $3 vectors; embedding: $4 (not ready; fallback to BM25 + hashed vectors)."],
];
Object.assign(EN, {
  "默认项目": "Default Project", "不使用": "None",
  "✨ AI 优化并补充提示词": "✨ AI Optimize & Enrich",
  "API Key（已保存）": "API Key (saved)",
  "LangChain：已安装，扩写/对话走 prompt | model | parser 链": "LangChain installed: expansion/chat runs prompt | model | parser",
  "Base URL 填 OpenAI 兼容地址，例如": "Base URL is an OpenAI-compatible endpoint, e.g.",
  "：把 system/human 消息模板化；": ": templates system/human messages;",
  "：插入多轮历史；": ": inserts multi-turn history;",
  "：OpenAI 兼容模型客户端；": ": OpenAI-compatible chat client;",
  "：把 AIMessage 转成字符串。": ": turns AIMessage into a string.",
  "链：": "Chain: ",
  "，变量通过": ", variables passed via ",
  "传入。": ".",
  "Prompt 结构：主体/角色 → 外观 → 动作 → 镜头构图 → 光线场景 → 画风 → 质量词；负面词单独列。": "Prompt structure: subject/character → appearance → action → framing → lighting/scene → style → quality; negative separately.",
  "JSON 输出约束：模板里明确字段、要求 only JSON；模型若带代码围栏或不稳定 JSON，用解析器做兜底。": "JSON constraint: specify fields and only-JSON; tolerate code fences with a fallback parser.",
  "代码位置：": "Code: ",
  "；详细讲义：": "; guide: ",
  "LLM 已配置": "LLM Configured",
  "工具：search_knowledge / inspect_workspace / expand_prompt / propose_job / finish。Agent 只生成任务草稿，必须人工点击确认后才入队，避免自动消耗 GPU。": "Tools: search_knowledge / inspect_workspace / expand_prompt / propose_job / finish. Agent only drafts jobs; a human must confirm before queueing, avoiding unintended GPU usage.",
  "状态": "Status", "任务": "Job", "进度": "Progress", "创建时间": "Created", "操作": "Actions",
  "下载图片": "Download Image", "音潮角色测试集": "Wuthering Waves test set",
  "选择上方数据集，或新建一个开始。": "Select a dataset above or create a new one.",
  "我": "Me", "artist（创建任务）": "artist (create jobs)", "viewer（只读）": "viewer (read-only)",
  "admin（管理员）": "admin (admin)",
  "自动选择：": "Auto selected: ",
  "。请先把模型放入 ComfyUI 的 models/checkpoints；本系统不内置或下载底模，成人命名模型会从列表中过滤。": ". Put models in ComfyUI's models/checkpoints; no checkpoints are bundled or downloaded, and adult-named models are filtered.",
  "家族：": "Family: ",
});
EN_DYNAMIC.push(
  [/^已配置 · (.+)$/, "Configured · $1"],
  [/^(\d+) 个可用$/, "$1 available"],
  [/^最近 (\d+) 条$/, "Latest $1 entries"],
  [/^别名：(.+)$/, "Aliases: $1"],
  [/^LoRA：(.+) · 强度 (.+) · 家族：(.+)$/, "LoRA: $1 · strength $2 · family $3"],
  [/^家族：(.+)$/, "Family: $1"],
);
Object.assign(EN, {
  "。Key 只保存在本机": ". The key is stored locally in",
  "，不会回显，也不写入仓库；也可用环境变量": ", never returned, never committed; env overrides:",
});
Object.assign(EN, {
  "API": "API", "API 自动化": "API Automation", "每行生成次数": "Generations per line",
  "API Token": "API Tokens", "自动化 API": "Automation API", "提交批量任务": "Submit Batch Job",
  "轮询任务": "Poll Job", "知识库检索": "Knowledge Search", "运行 Agent": "Run Agent", "复制": "Copy",
  "创建 Token": "Create Token", "撤销": "Revoke", "新 Token（只显示这一次，请立即复制）": "New token (shown once; copy now)",
  "还没有 API Token。": "No API tokens yet.", "Token 已创建": "Token created", "已复制 Token": "Token copied",
  "自动：": "Auto: ", "个底模": " checkpoints", "模式：": "Mode: ",
});
EN_DYNAMIC.push(
  [/^(\\d+) 次$/, "$1×"],
  [/^(\\d+) × (\\d+) = (\\d+) 张$/, "$1 × $2 = $3 images"],
  [/^自动：(.+)$/, "Auto: $1"],
  [/^(\\d+) 个底模$/, "$1 checkpoints"],
  [/^Engine: (.+)$/, "Engine: $1"],
);
Object.assign(EN, {
  "手动创作": "Manual", "AI 自动化": "AI Automation", "创作": "Create", "资产": "Assets", "智能": "AI", "系统": "System",
  "允许 AI 直接操作项目（创建/取消/重试任务、新建项目、添加知识）": "Allow AI to operate the project (create/cancel/retry jobs, create projects, add knowledge)",
  "让 AI 查看项目并执行操作：新建任务、查/取消/重试任务、新建项目、补充知识库。": "Let AI inspect and operate the project: create jobs, inspect/cancel/retry jobs, create projects, add knowledge.",
  "查看任务": "View Job", "知识库": "Knowledge Base", "AI 设置": "AI Settings", "分块": "Chunks",
  "允许 AI 直接操作项目（创建/取消/重试任务、新建项目、添加知识）": "Allow AI to operate the project (create/cancel/retry jobs, create projects, add knowledge)",
  "AI 未配置：请先到「AI 设置」填 Base URL、Key 和模型": "AI not configured: fill Base URL, key and model in AI Settings first.",
});
Object.assign(EN, {
  "手动输入…": "Manual input…", "输入本机 checkpoint 文件名": "Enter local checkpoint filename",
  "输入 LoRA 文件名": "Enter LoRA filename", "未安装": "Not installed",
});
Object.assign(EN, {
  "从电脑选择底模…": "Choose checkpoint file…", "从电脑选择 LoRA…": "Choose LoRA file…",
  "上传中…": "Uploading…", "已导入": "Imported", "模型上传失败": "Model upload failed",
});
Object.assign(EN, {
  "打开图片文件夹": "Open images folder", "打开训练文件夹": "Open training folder",
  "选择图片文件夹": "Choose image folder", "图片目录：": "Images path: ",
});
Object.assign(EN, {
  "分析 LoRA": "Analyze LoRA", "分析数据集": "Analyze Dataset", "开始分析": "Analyze",
  "导入新角色（跳过已有": "Import new (skip existing", "覆盖导入": "Overwrite import",
  "保存修改": "Save Changes", "取消编辑": "Cancel Edit", "编辑": "Edit", "角色提示词": "Character prompt",
  "负向提示词": "Negative prompt", "分析": "Analyze", "填入下方表单": "Fill form below",
});
Object.assign(EN, {
  "从 LoRA 分析角色": "Analyze characters from LoRA", "把 LoRA 文件拖到这里": "Drop a LoRA file here",
  "打开 LoRA 文件夹": "Open LoRA folder", "去模型页": "Models", "分析本机 LoRA": "Analyze local LoRA",
  "添加图片": "Add image", "身份卡": "Character card", "支持 .safetensors；也可以直接分析本机已有 LoRA": "Supports .safetensors; or analyze an installed LoRA",
});
function translateUiText(raw) {
  if (!raw) return raw;
  const key = raw.trim();
  if (!key) return raw;
  let out = EN[key];
  if (out === undefined) {
    for (const pair of EN_DYNAMIC) {
      if (pair[0].test(key)) { out = key.replace(pair[0], pair[1]); break; }
    }
  }
  return out === undefined ? raw : raw.replace(key, out);
}
const I18N_SKIP = "textarea, input, pre, code, script, style, .prompt, .cap, .no-i18n, #ai-chat-log";
function applyLanguage(root = document.body) {
  const en = state.lang === "en";
  document.documentElement.lang = en ? "en" : "zh-CN";
  document.title = en ? "Anime Studio · Console" : "Anime Studio · 二次元工作室控制台";
  [document.getElementById("lang-toggle"), document.getElementById("lang-toggle-auth")].forEach((b) => {
    if (b) b.textContent = en ? "中文" : "English";
  });
  const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT, {
    acceptNode(node) {
      const parent = node.parentElement;
      if (!parent) return NodeFilter.FILTER_REJECT;
      if (parent.closest(I18N_SKIP)) return NodeFilter.FILTER_REJECT;
      return NodeFilter.FILTER_ACCEPT;
    },
  });
  const nodes = [];
  while (walker.nextNode()) nodes.push(walker.currentNode);
  nodes.forEach((node) => {
    const raw = node.nodeValue || "";
    if (!en) {
      if (node.__zh !== undefined) node.nodeValue = node.__zh;
      return;
    }
    const out = translateUiText(raw);
    if (out !== raw) {
      if (node.__zh === undefined) node.__zh = raw;
      node.nodeValue = out;
    }
  });
  root.querySelectorAll("input[placeholder], textarea[placeholder]").forEach((el) => {
    if (el.closest(".no-i18n")) return;
    if (!en) {
      if (el.__zhPlaceholder !== undefined) el.placeholder = el.__zhPlaceholder;
      return;
    }
    const out = translateUiText(el.placeholder);
    if (out !== el.placeholder) {
      if (el.__zhPlaceholder === undefined) el.__zhPlaceholder = el.placeholder;
      el.placeholder = out;
    }
  });
  const titleEl = document.getElementById("page-title");
  if (titleEl && state.me && state.view) {
    if (state.view === "agent") {
      titleEl.textContent = en ? "Workbench · AI Automation" : "工作台 · AI 自动化";
    } else {
      titleEl.textContent = en ? (TITLES_EN[state.view] || TITLES[state.view] || state.view) : (TITLES[state.view] || state.view);
    }
    const subEl = document.getElementById("page-sub");
    if (subEl) subEl.textContent = (en ? SUBS_EN : SUBS_ZH)[state.view] || "";
  }
}
function toggleLanguage() {
  state.lang = state.lang === "en" ? "zh" : "en";
  localStorage.setItem("studio_lang", state.lang);
  applyLanguage();
  toast(state.lang === "en" ? "Language: English" : "语言：中文", "ok");
}


function toast(msg, kind = "") {
  const el = $("#toast");
  el.textContent = (state.lang === "en" ? (EN[msg] || msg) : msg);
  el.className = "toast " + kind;
  el.classList.remove("hidden");
  clearTimeout(state.toastTimer);
  state.toastTimer = setTimeout(() => el.classList.add("hidden"), 3500);
}

async function api(path, opts = {}) {
  const init = { method: opts.method || "GET", credentials: "same-origin", headers: {} };
  if (opts.body !== undefined) {
    init.headers["Content-Type"] = "application/json";
    init.body = JSON.stringify(opts.body);
  }
  const r = await fetch(path, init);
  let data = {};
  try { data = await r.json(); } catch (e) {}
  if (r.status === 401) {
    showAuth(false);
    throw new Error(data.detail || "请先登录");
  }
  if (!r.ok) throw new Error(data.detail || data.error || ("请求失败 " + r.status));
  return data;
}

function fmtTime(s) {
  if (!s) return "";
  try { return new Date(s).toLocaleString(state.lang === "en" ? "en-US" : "zh-CN", { hour12: false }); } catch (e) { return s; }
}

function clearPoll() {
  if (state.pollTimer) { clearTimeout(state.pollTimer); state.pollTimer = null; }
}

function showAuth(setupRequired) {
  clearPoll();
  state.me = null;
  $("#app-view").classList.add("hidden");
  $("#auth-view").classList.remove("hidden");
  $("#setup-box").classList.toggle("hidden", !setupRequired);
  $("#login-box").classList.toggle("hidden", !!setupRequired);
  $("#login-hint").textContent = setupRequired ? "" : (state.lang === "en" ? "First launch: create the admin account. Later accounts are added by an admin under Users." : "首次启动先创建管理员；之后的新账号由管理员在「用户管理」里添加。");
  refreshAuthHealth();
  applyLanguage();
}

async function refreshAuthHealth() {
  try {
    const h = await fetch("/api/health").then((r) => r.json());
    const el = $("#comfy-status");
    const c = h.comfyui || {};
    el.className = "status-line " + (c.connected ? "ok" : "bad");
    el.textContent = c.connected ? ((state.lang === "en" ? "ComfyUI connected · " : "ComfyUI 已连接 · ") + (c.comfyui || "")) : ((state.lang === "en" ? "ComfyUI disconnected: " : "ComfyUI 未连接：") + (c.error || c.comfyui || ""));
    if (h.setup_required !== undefined) {
      $("#setup-box").classList.toggle("hidden", !h.setup_required);
      $("#login-box").classList.toggle("hidden", !!h.setup_required);
    }
  } catch (e) {
    $("#comfy-status").textContent = "无法访问 WebUI 服务";
  }
}

async function boot() {
  try {
    const h = await fetch("/api/health").then((r) => r.json());
    if (h.setup_required) { showAuth(true); return; }
    try {
      const me = await api("/api/auth/me");
      state.me = me.user;
      showApp();
    } catch (e) {
      showAuth(false);
    }
  } catch (e) {
    showAuth(false);
  }
  applyLanguage();
}

function showApp() {
  clearPoll();
  $("#auth-view").classList.add("hidden");
  $("#app-view").classList.remove("hidden");
  $("#me-name").textContent = state.me.username;
  $("#me-role").textContent = ({ admin: "管理员", artist: "画师", viewer: "只读" }[state.me.role] || state.me.role);
  $$("#nav button[data-admin]").forEach((b) => { b.style.display = state.me.role === "admin" ? "" : "none"; });
  refreshHealthPill();
  setView("dashboard");
  applyLanguage();
}

async function refreshHealthPill() {
  const el = $("#comfy-pill");
  try {
    const h = await fetch("/api/health").then((r) => r.json());
    const c = h.comfyui || {};
    el.textContent = c.connected ? (state.lang === "en" ? "ComfyUI online" : "ComfyUI 在线") : (state.lang === "en" ? "ComfyUI disconnected" : "ComfyUI 未连接");
    el.className = "pill " + (c.connected ? "ok" : "bad");
    if (!c.connected) toast("ComfyUI 未连接：" + (c.error || ""), "err");
  } catch (e) {
    el.textContent = "服务异常";
    el.className = "pill bad";
  }
}

function setView(view) {
  clearPoll();
  if (["users", "audit"].includes(view) && state.me.role !== "admin") view = "dashboard";
  state.view = view;
  const navView = view === "agent" ? "dashboard" : view;
  $$("#nav button").forEach((b) => b.classList.toggle("active", b.dataset.view === navView));
  if (view === "agent") {
    $("#page-title").textContent = state.lang === "en" ? "Workbench · AI Automation" : "工作台 · AI 自动化";
  } else {
    $("#page-title").textContent = state.lang === "en" ? (TITLES_EN[view] || TITLES[view] || view) : (TITLES[view] || view);
  }
  $("#page-sub").textContent = (state.lang === "en" ? SUBS_EN : SUBS_ZH)[view] || "";
  render();
}

async function render() {
  const target = { dashboard: renderDashboard, ai: renderAI, knowledge: renderKnowledge, agent: renderAgent, api: renderAPI, jobs: renderJobs, gallery: renderGallery, characters: renderCharacters, models: renderModels, datasets: renderDatasets, users: renderUsers, audit: renderAudit }[state.view];
  if (!target) return;
  try { await target(); } catch (e) { $("#view").innerHTML = `<div class="card"><div class="empty">${esc(e.message)}</div></div>`; }
  applyLanguage();
}

async function loadBase(force = false) {
  if (!force && state.projects.length) return;
  const [p, m] = await Promise.all([
    api("/api/projects"),
    api("/api/models").catch((e) => ({ models: [], auto: null, loras: [], error: e.message })),
  ]);
  state.projects = p.projects || [];
  state.models = m.models || [];
  state.autoModel = m.auto || null;
  state.loras = m.loras || [];
  state.samplers = m.samplers || [];
  state.schedulers = m.schedulers || [];
  state.anima = m.anima || null;
  state.modelError = m.error || "";
}

function samplerOptions(selected = "euler_ancestral") {
  const list = (state.samplers && state.samplers.length) ? state.samplers : ["euler_ancestral", "euler", "er_sde", "dpmpp_2m"];
  if (selected && !list.includes(selected)) selected = list[0];
  return list.map((n) => `<option value="${esc(n)}"${n === selected ? " selected" : ""}>${esc(n)}</option>`).join("");
}
function schedulerOptions(selected = "normal") {
  const list = (state.schedulers && state.schedulers.length) ? state.schedulers : ["normal", "simple", "karras"];
  if (selected && !list.includes(selected)) selected = list[0];
  return list.map((n) => `<option value="${esc(n)}"${n === selected ? " selected" : ""}>${esc(n)}</option>`).join("");
}

function modelOptions(selected = "auto") {
  const rows = [`<option value="auto">自动${state.autoModel ? "（" + esc(state.autoModel) + "）" : "（未检测到底模）"}</option>`];
  state.models.forEach((m) => rows.push(`<option value="${esc(m.name)}"${m.name === selected ? " selected" : ""}>${esc(m.name)} · ${esc(m.family)}</option>`));
  return rows.join("");
}

function jobRow(j) {
  const pct = j.total ? Math.round(((j.done + j.failed) / j.total) * 100) : 0;
  return `<tr>
    <td>#${j.id}</td>
    <td>${esc(j.name)}<div class="muted small">${esc(j.project_name || "")}</div></td>
    <td><span class="badge ${BADGE[j.status] || ""}">${STATUS[j.status] || j.status}</span></td>
    <td>${j.done}/${j.total}${j.failed ? ` <span class="badge err">失败 ${j.failed}</span>` : ""}<div class="progress"><i style="width:${pct}%"></i></div></td>
    <td class="muted small">${fmtTime(j.created_at)}</td>
    <td><div class="actions">
      <button class="small-btn" data-job-view="${j.id}">查看</button>
      ${["queued", "running"].includes(j.status) ? `<button class="small-btn danger" data-job-cancel="${j.id}">取消</button>` : ""}
      ${["failed", "completed_with_errors", "canceled"].includes(j.status) ? `<button class="small-btn" data-job-retry="${j.id}">重试</button>` : ""}
      <button class="small-btn danger" data-job-delete="${j.id}">删除</button>
      <a class="small-btn" style="color:#93c5fd;text-decoration:none;padding:6px 10px;border:1px solid var(--line);border-radius:9px" href="/api/jobs/${j.id}/export">导出</a>
    </div></td>
  </tr>`;
}

async function renderDashboard() {
  await loadBase(true);
  const dash = await api("/api/dashboard");
  if (state.view !== "dashboard") return;
  let aiCfg = { configured: false };
  try { aiCfg = (await api("/api/ai/settings")).settings || aiCfg; } catch (e) { aiCfg = { configured: false }; }
  const savedMode = localStorage.getItem("studio_expand_mode");
  let expandMode = ["none", "plugin", "ai"].includes(savedMode) ? savedMode : (aiCfg.configured ? "ai" : "plugin");
  if (expandMode === "ai" && !aiCfg.configured) expandMode = "plugin";
  const projects = state.projects;
  const optProjects = projects.map((p) => `<option value="${p.id}">${esc(p.name)}</option>`).join("");
  const samples = [
    "银发红围巾的动漫少女站在樱花树下，日系赛璐璐风格，干净线条，柔和光影",
    "粉发蓝眼少女穿白色礼服，在星空下侧身微笑，二次元插画，精致脸部",
    "雨夜霓虹街道，动漫风短发少女撑透明伞，赛博朋克，高对比光影",
  ];
  const projOptions = projects.map((p) => `<option value="${p.id}">${esc(p.name)}</option>`).join("");
  $("#view").innerHTML = `
    <div class="grid-stats">
      <div class="stat"><span>项目</span><b>${dash.projects}</b></div>
      <div class="stat"><span>任务总数</span><b>${dash.jobs}</b></div>
      <div class="stat"><span>排队/进行中</span><b>${dash.active_jobs}</b></div>
      <div class="stat"><span>已生成图片</span><b>${dash.images}</b></div>
    </div>
    <div class="workbench-tabs"><button class="active" data-wb="manual">手动创作</button><button data-wb="agent">AI 自动化</button></div>
    <div class="grid-2">
      <div class="card">
        <div class="card-title-row"><h2>新建批量任务</h2><span class="badge purple">二次元 · 单 GPU 串行</span></div>
        <form id="job-form">
          <div class="form-grid narrow">
            <div><label>项目</label><select id="q-project">${optProjects}</select><button type="button" class="small-btn danger" id="del-project" style="margin-top:6px">删除当前项目</button></div>
            <div><label>任务名称</label><input id="q-name" value="二次元批量出图"></div>
            <div class="wide"><label>提示词（每行一条）<span id="q-total" class="muted small" style="margin-left:8px"></span></label>
              <textarea id="q-prompts" placeholder="银发红围巾的动漫少女站在樱花树下，日系赛璐璐风格，干净线条"></textarea>
              <div class="muted small" style="margin-top:6px">角色名可直接写；支持 CSV/TXT。
                <label style="display:inline-block;margin:6px 0 0 8px;padding:4px 9px;border:1px solid var(--line);border-radius:8px;cursor:pointer">导入 CSV/TXT<input type="file" id="q-csv" accept=".csv,.txt" style="display:none"></label>
                <span id="q-csv-hint"></span>
              </div>
            </div>
            <div><label>底模</label><select id="q-model">${modelOptions("auto")}</select>
              <div class="actions" style="margin-top:6px"><button type="button" class="small-btn" id="q-model-pick">从电脑选择底模…</button><input type="file" id="q-model-file" accept=".safetensors,.ckpt,.pt,.pth,.bin" style="display:none"><span class="muted small" id="q-model-file-msg"></span></div></div>
            <div><label>尺寸预设</label><select id="q-size">
              <option value="1216x832">横图 1216×832（推荐）</option>
              <option value="832x1216">竖图 832×1216</option>
              <option value="1024x1024">方图 1024×1024</option>
              <option value="768x768">小图 768×768</option>
              <option value="512x768">SD1.5 竖图 512×768</option>
            </select></div>
            <div><label>宽</label><input id="q-width" type="number" min="256" max="2048" step="8" value="1216"></div>
            <div><label>高</label><input id="q-height" type="number" min="256" max="2048" step="8" value="832"></div>
            <div><label>步数</label><input id="q-steps" type="number" min="1" max="80" value="30"></div>
            <div><label>CFG</label><input id="q-cfg" type="number" min="0" max="20" step="0.5" value="5.5"></div>
            <div><label>采样器</label><select id="q-sampler">${samplerOptions("euler_ancestral")}</select></div>
            <div><label>调度器</label><select id="q-scheduler">${schedulerOptions("normal")}</select></div>
            <div><label>LoRA</label><select id="q-lora"><option value="none">不使用</option>${state.loras.map((n) => `<option value="${esc(n)}">${esc(n)}</option>`).join("")}</select>
              <div class="actions" style="margin-top:6px"><button type="button" class="small-btn" id="q-lora-pick">从电脑选择 LoRA…</button><input type="file" id="q-lora-file" accept=".safetensors,.ckpt,.pt,.pth,.bin" style="display:none"><span class="muted small" id="q-lora-file-msg"></span></div></div>
            <div><label>LoRA 强度</label><input id="q-lora-strength" type="number" min="0" max="2" step="0.05" value="0.8"></div>
            <div><label>种子策略</label><select id="q-seed-mode"><option value="random">每次随机</option><option value="fixed">固定序列（base + 序号）</option></select></div>
            <div><label>基础种子</label><input id="q-seed" type="number" min="0" value="0" disabled></div>
            <div class="check-row"><input type="checkbox" id="q-hires" checked><label for="q-hires">启用高清修复</label></div>
            <div><label>放大倍率</label><input id="q-hires-scale" type="number" min="1" max="2" step="0.05" value="1.35"></div>
            <div><label>重绘强度</label><input id="q-hires-denoise" type="number" min="0.05" max="0.8" step="0.05" value="0.4"></div>
            <div><label>每行生成次数</label><select id="q-repeat">
              <option value="1">1 次</option><option value="2">2 次</option><option value="3">3 次</option><option value="4">4 次</option><option value="6">6 次</option><option value="8">8 次</option>
            </select></div>
            <div style="grid-column:1/-1"><label>提示词处理</label><select id="q-expand-mode">
              <option value="none"${expandMode === "none" ? " selected" : ""}>不扩写（直接使用原文）</option>
              <option value="plugin"${expandMode === "plugin" ? " selected" : ""}>插件本地规则扩写（不调用 API Key）</option>
              <option value="ai"${expandMode === "ai" ? " selected" : ""}>AI 自动扩写并补充（提交时后台执行${aiCfg.configured ? "" : "，尚未配置"}）</option>
            </select></div>
            <div class="form-actions" style="grid-column:1/-1;margin-top:0">
              <button type="button" id="q-ai-optimize" class="primary">✨ AI 优化并补充提示词</button>
              <select id="q-ai-mode" style="width:auto;min-width:120px"><option value="character">角色立绘</option><option value="anime">通用二次元</option><option value="style">画风</option><option value="scene">场景氛围</option></select>
              <select id="q-style-add" style="width:auto;min-width:130px">
                <option value="">追加风格词…</option><option value="日系赛璐璐插画风格，干净线条，柔和上色">日系赛璐璐</option><option value="厚涂插画风格，丰富笔触，层次光影">厚涂插画</option><option value="赛博朋克风格，霓虹灯光，高对比">赛博朋克</option><option value="柔和逆光，电影感构图，细腻光影">柔和逆光</option>
              </select>
              <button type="button" id="q-style-apply">追加到每行</button>
              <span class="muted" id="q-ai-msg">${aiCfg.configured ? "AI 已配置，可一键优化当前提示词" : "AI 未配置：可先到「AI 提示词」填 Key，或使用插件本地扩写"}</span>
            </div>
          </div>
          <div class="form-actions">
            <button type="submit" class="primary" id="q-submit">加入队列并出图</button>
            <button type="button" id="q-sample">填入示例</button>
            <span class="muted" id="q-msg"></span>
          </div>
        </form>
      </div>
      <div class="card">
        <div class="card-title-row"><h3>最近任务</h3><button class="small-btn" id="to-jobs">全部任务</button></div>
        ${dash.recent_jobs.length ? `<table class="table"><tbody>${dash.recent_jobs.map(jobRow).join("")}</tbody></table>` : `<div class="empty">还没有任务，先在左侧创建第一批。</div>`}
        <div class="job-detail" id="dash-job-detail"></div>
      </div>
    </div>
    ${state.modelError ? `<div class="card"><div class="empty">读取模型失败：${esc(state.modelError)}</div></div>` : ""}
  `;
  bindJobActions($("#view"));
  $$("#view [data-wb]").forEach((b) => b.addEventListener("click", () => setView(b.dataset.wb === "agent" ? "agent" : "dashboard")));
  const form = $("#job-form");
  const modelSel = $("#q-model");
  const applyProfile = () => {
    const m = state.models.find((x) => x.name === modelSel.value);
    const pc = m && m.profile;
    if (!pc) return;
    $("#q-width").value = pc.width; $("#q-height").value = pc.height; $("#q-steps").value = pc.steps;
    $("#q-cfg").value = pc.cfg;
    if ([...$("#q-sampler").options].some((o) => o.value === pc.sampler_name)) $("#q-sampler").value = pc.sampler_name;
    if ([...$("#q-scheduler").options].some((o) => o.value === pc.scheduler)) $("#q-scheduler").value = pc.scheduler;
    $("#q-hires").checked = !!pc.hires_fix; $("#q-hires-scale").value = pc.hires_scale; $("#q-hires-denoise").value = pc.hires_denoise;
  };
  modelSel.addEventListener("change", applyProfile);
  const loraSel = $("#q-lora");
  const uploadModelFile = (kind, file, selectEl, msgEl) => {
    if (!file) return;
    const msg = msgEl || null;
    const xhr = new XMLHttpRequest();
    const url = `/api/models/import?kind=${kind}&filename=${encodeURIComponent(file.name)}`;
    xhr.open("POST", url, true);
    xhr.upload.onprogress = (ev) => { if (msg) msg.textContent = ev.lengthComputable ? `上传中 ${Math.round(ev.loaded / ev.total * 100)}%` : "上传中…"; };
    xhr.onerror = () => { if (msg) msg.textContent = "上传失败"; toast("模型上传失败", "err"); };
    xhr.onload = () => {
      try {
        const data = JSON.parse(xhr.responseText || "{}");
        if (xhr.status >= 400) throw new Error(data.detail || ("HTTP " + xhr.status));
        const name = data.name;
        if (![...selectEl.options].some((o) => o.value === name)) {
          const opt = document.createElement("option"); opt.value = name; opt.textContent = name; selectEl.appendChild(opt);
        }
        selectEl.value = name;
        if (kind === "checkpoint" && !state.models.some((m) => m.name === name)) { state.models.push({ name, family: "Imported", profile: null }); }
        if (kind === "lora" && !state.loras.includes(name)) state.loras.push(name);
        if (msg) msg.textContent = "已导入 " + name;
        toast("已导入 " + name, "ok");
      } catch (e) { if (msg) msg.textContent = e.message; toast(e.message, "err"); }
    };
    xhr.send(file);
    if (msg) msg.textContent = "上传中…";
  };
  $("#q-model-pick").addEventListener("click", () => $("#q-model-file").click());
  $("#q-lora-pick").addEventListener("click", () => $("#q-lora-file").click());
  $("#q-model-file").addEventListener("change", (ev) => uploadModelFile("checkpoint", ev.target.files[0], modelSel, $("#q-model-file-msg")));
  $("#q-lora-file").addEventListener("change", (ev) => uploadModelFile("lora", ev.target.files[0], loraSel, $("#q-lora-file-msg")));
  $("#q-size").addEventListener("change", () => {
    const [w, h] = $("#q-size").value.split("x");
    $("#q-width").value = w; $("#q-height").value = h;
  });
  $("#q-seed-mode").addEventListener("change", () => { $("#q-seed").disabled = $("#q-seed-mode").value !== "fixed"; });
  $("#q-sample").addEventListener("click", () => {
    $("#q-prompts").value = samples.join("\n");
    if (modelSel.value === "auto" && state.autoModel) toast("将使用自动底模：" + state.autoModel, "ok");
  });
  state.csvSeeds = null;
  $("#q-csv").addEventListener("change", async (ev) => {
    const file = ev.target.files && ev.target.files[0];
    if (!file) return;
    try {
      const text = await file.text();
      const prompts = [];
      const seeds = [];
      let allSeeded = true;
      text.split(/\r?\n/).forEach((raw) => {
        const line = raw.trim();
        if (!line) return;
        if (/^(seed\s*,?\s*)?prompt$/i.test(line)) return;
        let prompt = line, seed = null;
        const sep = line.includes("\t") ? "\t" : (line.includes("|") ? "|" : ",");
        const parts = line.split(sep);
        if (parts.length >= 2 && /^\d+$/.test(parts[0].trim())) {
          seed = parseInt(parts.shift().trim(), 10);
          prompt = parts.join(sep).trim().replace(/^"|"$/g, "");
        }
        if (prompt) { prompts.push(prompt); seeds.push(seed); if (seed === null) allSeeded = false; }
      });
      if (!prompts.length) { toast("文件里没有可用提示词", "err"); return; }
      $("#q-prompts").value = prompts.join("\n");
      state.csvSeeds = allSeeded ? seeds : null;
      $("#q-csv-hint").textContent = "已导入 " + prompts.length + " 条" + (allSeeded ? "（含独立 seed）" : "");
      toast("已导入 " + prompts.length + " 条提示词", "ok");
    } catch (e) { toast("读取失败：" + e.message, "err"); }
  });
  $("#to-jobs").addEventListener("click", () => setView("jobs"));
  const pendingAiPrompt = sessionStorage.getItem("studio_ai_prompt");
  if (pendingAiPrompt) {
    $("#q-prompts").value = pendingAiPrompt;
    sessionStorage.removeItem("studio_ai_prompt");
    toast("已填入 AI 扩写结果", "ok");
  }
  $("#q-expand-mode").addEventListener("change", () => {
    localStorage.setItem("studio_expand_mode", $("#q-expand-mode").value);
  });
  const updateTotal = () => {
    const n = $("#q-prompts").value.split(/\r?\n/).map((x) => x.trim()).filter(Boolean).length;
    const r = parseInt($("#q-repeat").value, 10) || 1;
    const total = n * r;
    const el = $("#q-total");
    if (el) el.textContent = total ? `${n} × ${r} = ${total} 张` : "";
    if (el) el.style.color = total > 30 ? "#fca5a5" : "";
  };
  $("#q-prompts").addEventListener("input", updateTotal);
  $("#q-repeat").addEventListener("change", updateTotal);
  updateTotal();
  $("#q-style-apply").addEventListener("click", () => {
    const extra = $("#q-style-add").value;
    if (!extra) { toast("先选一个风格", "err"); return; }
    const lines = $("#q-prompts").value.split(/\r?\n/).map((x) => x.trim()).filter(Boolean);
    if (!lines.length) { toast("请先输入提示词", "err"); return; }
    $("#q-prompts").value = lines.map((x) => x.includes(extra) ? x : (x + "，" + extra)).join("\n");
    $("#q-ai-msg").textContent = "已为 " + lines.length + " 行追加风格词";
  });
  $("#q-ai-optimize").addEventListener("click", async () => {
    const lines = $("#q-prompts").value.split(/\r?\n/).map((x) => x.trim()).filter(Boolean);
    if (!lines.length) { toast("请先输入提示词", "err"); return; }
    if (lines.length > 30) { toast("最多优化 30 条", "err"); return; }
    if (!aiCfg.configured) { toast("AI 未配置：请先到「AI 提示词」填 Base URL、Key 和模型", "err"); return; }
    const btn = $("#q-ai-optimize"), msg = $("#q-ai-msg");
    btn.disabled = true; msg.textContent = "AI 正在优化 " + lines.length + " 条提示词…";
    try {
      const r = await api("/api/ai/expand-batch", { method: "POST", body: { ideas: lines, mode: $("#q-ai-mode").value, language: "en", extra: "", use_rag: true } });
      const res = r.results || [];
      const out = lines.map((line, i) => (res[i] && res[i].ok && res[i].positive) ? res[i].positive : line);
      $("#q-prompts").value = out.join("\n");
      $("#q-expand-mode").value = "none";
      localStorage.setItem("studio_expand_mode", "none");
      const failed = res.filter((x) => !x.ok).length;
      msg.textContent = "优化完成：" + r.done + "/" + r.total + "，已切到「不扩写」避免重复调用" + (failed ? "；失败 " + failed + " 条保留原文" : "");
      toast("提示词已优化并补充", "ok");
    } catch (e) { msg.textContent = e.message; toast(e.message, "err"); }
    finally { btn.disabled = false; }
  });
  $("#del-project").addEventListener("click", async () => {
    const pid = $("#q-project").value;
    const p = projects.find((x) => String(x.id) === String(pid));
    if (!p || !confirm(`确认删除项目「${p.name}」？项目下必须没有任务。`)) return;
    try {
      await api("/api/projects/" + pid, { method: "DELETE" });
      state.projects = [];
      toast("项目已删除", "ok");
      renderDashboard();
    } catch (e) { toast(e.message, "err"); }
  });
  form.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const prompts = $("#q-prompts").value.split(/\r?\n/).map((s) => s.trim()).filter(Boolean);
    if (!prompts.length) { $("#q-msg").textContent = "请至少写一条提示词"; return; }
    const repeat = parseInt($("#q-repeat").value, 10) || 1;
    if (prompts.length * repeat > 30) { $("#q-msg").textContent = "提示词条数 × 每行次数不能超过 30"; return; }
    const body = {
      project_id: parseInt($("#q-project").value, 10),
      name: $("#q-name").value.trim() || "二次元批量出图",
      prompts,
      model: modelSel.value || "auto",
      width: parseInt($("#q-width").value, 10) || 1216,
      height: parseInt($("#q-height").value, 10) || 832,
      steps: parseInt($("#q-steps").value, 10) || 30,
      cfg: parseFloat($("#q-cfg").value) || 5.5,
      sampler_name: $("#q-sampler").value,
      scheduler: $("#q-scheduler").value,
      lora_name: loraSel.value || "none",
      lora_strength: parseFloat($("#q-lora-strength").value) || 0.8,
      hires_fix: $("#q-hires").checked,
      hires_scale: parseFloat($("#q-hires-scale").value) || 1.35,
      hires_denoise: parseFloat($("#q-hires-denoise").value) || 0.4,
      expand_prompt: $("#q-expand-mode").value !== "none",
      expand_mode: $("#q-expand-mode").value,
      seed_mode: $("#q-seed-mode").value,
      base_seed: parseInt($("#q-seed").value, 10) || 0,
      repeat,
    };
    if (state.csvSeeds && state.csvSeeds.length === prompts.length) body.seeds = state.csvSeeds;
    $("#q-submit").disabled = true; $("#q-msg").textContent = "提交中…";
    try {
      const r = await api("/api/jobs", { method: "POST", body });
      state.selectedJob = r.job_id;
      toast("任务 #" + r.job_id + " 已加入队列", "ok");
      setView("jobs");
    } catch (e) {
      $("#q-msg").textContent = e.message; toast(e.message, "err");
    } finally { $("#q-submit").disabled = false; }
  });
}

function bindJobActions(root) {
  root.querySelectorAll("[data-job-view]").forEach((b) => b.addEventListener("click", () => { state.selectedJob = parseInt(b.dataset.jobView, 10); if (state.view !== "jobs") setView("jobs"); else loadSelectedJob(); }));
  root.querySelectorAll("[data-job-cancel]").forEach((b) => b.addEventListener("click", async () => {
    try { await api(`/api/jobs/${b.dataset.jobCancel}/cancel`, { method: "POST" }); toast("已请求取消", "ok"); loadSelectedJob(); render(); } catch (e) { toast(e.message, "err"); }
  }));
  root.querySelectorAll("[data-job-retry]").forEach((b) => b.addEventListener("click", async () => {
    try { await api(`/api/jobs/${b.dataset.jobRetry}/retry`, { method: "POST" }); toast("已重新排队", "ok"); loadSelectedJob(); render(); } catch (e) { toast(e.message, "err"); }
  }));
  root.querySelectorAll("[data-item-retry]").forEach((b) => b.addEventListener("click", async () => {
    const [jid, idx] = b.dataset.itemRetry.split(":");
    try {
      await api(`/api/jobs/${jid}/items/${idx}/retry`, { method: "POST" });
      toast("失败项已重新排队", "ok");
      loadSelectedJob();
    } catch (e) { toast(e.message, "err"); }
  }));
  root.querySelectorAll("[data-job-delete]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("确认删除这个任务及其输出图片？")) return;
    try {
      await api(`/api/jobs/${b.dataset.jobDelete}`, { method: "DELETE" });
      if (String(state.selectedJob) === String(b.dataset.jobDelete)) state.selectedJob = null;
      toast("任务已删除", "ok");
      setView(state.view);
    } catch (e) { toast(e.message, "err"); }
  }));
}

function openViewer(items, index = 0) {
  if (!items || !items.length) return;
  state.viewer = { items, index: Math.max(0, Math.min(index, items.length - 1)) };
  renderViewer();
  $("#image-viewer").classList.remove("hidden");
}
function renderViewer() {
  const { items, index } = state.viewer;
  const it = items[index] || {};
  $("#viewer-img").src = it.url || "";
  $("#viewer-caption").textContent = it.prompt || "";
  $("#viewer-info").textContent = (it.meta || "") + (items.length > 1 ? ` · ${index + 1}/${items.length}` : "");
  const dl = $("#viewer-download");
  dl.href = it.url || "#";
  dl.download = it.download || "image.png";
  $("#viewer-prev").style.display = items.length > 1 ? "" : "none";
  $("#viewer-next").style.display = items.length > 1 ? "" : "none";
}
function closeViewer() {
  $("#image-viewer").classList.add("hidden");
  $("#viewer-img").src = "";
}
function stepViewer(delta) {
  const { items, index } = state.viewer;
  if (!items.length) return;
  state.viewer.index = (index + delta + items.length) % items.length;
  renderViewer();
}
function _galleryViewerItems(items) {
  return items.map((it) => ({
    url: it.image_url, prompt: it.prompt || "",
    meta: [it.project_name, it.job_name, "seed " + it.seed].filter(Boolean).join(" · "),
    download: `studio_item_${it.id}.png`,
  }));
}

function _aiResultHtml(r) {
  if (!r) return "";
  const positive = r.positive || "";
  const negative = r.negative || "";
  return `
    <div class="kv">扩写引擎：${esc(r.engine || "-")} · 模型：${esc(r.model || "-")} · 模式：${esc(r.mode || "-")}</div>
    <label style="margin-top:8px">正向提示词</label>
    <textarea id="ai-positive" style="min-height:100px">${esc(positive)}</textarea>
    <label style="margin-top:8px">负向提示词</label>
    <textarea id="ai-negative" style="min-height:60px">${esc(negative)}</textarea>
    <div class="kv" style="margin-top:8px">说明：${esc(r.notes || "无")}</div>
    ${(r.sources && r.sources.length) ? `<div class="kv" style="margin-top:8px">RAG 来源：${r.sources.map((s) => `《${esc(s.doc_name)}》#${s.chunk_index + 1}（${s.score}）`).join("；")}</div>` : ""}
    <div class="actions" style="margin-top:8px">
      <button class="small-btn" id="ai-copy-pos">复制正向</button>
      <button class="small-btn primary" id="ai-fill">填入工作台</button>
    </div>`;
}

async function renderAI() {
  let settings = {};
  try { settings = (await api("/api/ai/settings")).settings || {}; } catch (e) { settings = {}; }
  if (state.view !== "ai") return;
  const admin = state.me.role === "admin";
  const keyPlaceholder = settings.has_key ? ("已保存 " + (settings.key_hint || "****") + "，留空保持不变") : "sk-...";
  const configured = settings.configured
    ? `<span class="badge ok">已配置 · ${esc(settings.engine)}</span>`
    : `<span class="badge warn">未配置 API</span>`;
  $("#view").innerHTML = `
    <div class="grid-2">
      <div class="card">
        <div class="card-title-row"><h2>LLM API 设置</h2><div class="actions">${configured}</div></div>
        <div class="form-grid" style="margin-top:12px">
          <div class="wide"><label>Base URL</label><input id="ai-base" value="${esc(settings.base_url || "")}" placeholder="https://api.deepseek.com/v1"></div>
          <div><label>模型</label><input id="ai-model" value="${esc(settings.model || "")}" placeholder="deepseek-chat"></div>
          <div><label>API Key（${settings.has_key ? "已保存" : "未保存"}）</label><input id="ai-key" type="password" autocomplete="new-password" placeholder="${esc(keyPlaceholder)}"></div>
          <div><label>temperature</label><input id="ai-temp" type="number" step="0.1" min="0" max="2" value="${settings.temperature != null ? settings.temperature : 0.6}"></div>
          <div><label>max_tokens</label><input id="ai-tokens" type="number" step="64" min="128" max="4096" value="${settings.max_tokens != null ? settings.max_tokens : 900}"></div>
        </div>
        <div class="form-actions">
          ${admin ? `<button class="primary" id="ai-save">保存设置</button>` : `<span class="muted">只有管理员可以修改 Key；当前角色只读展示。</span>`}
          <button id="ai-test">测试连接</button>
          ${admin && settings.has_key ? `<button class="small-btn danger" id="ai-clear-key">清除已存 Key</button>` : ""}
          <span class="muted" id="ai-settings-msg"></span>
        </div>
        <div class="muted small" style="margin-top:8px">Key 仅保存在本机，不回显；支持 <code>STUDIO_LLM_*</code> 环境变量。</div>
      </div>
      <div class="card">
        <div class="card-title-row"><h2>提示词教练</h2><span class="badge">Prompt Coach</span><button class="small-btn" id="ai-chat-clear">清空对话</button></div>
        <div id="ai-chat-log" style="max-height:360px;overflow:auto;display:flex;flex-direction:column;gap:8px;margin-bottom:10px">
          ${state.aiChat.length ? state.aiChat.map((m) => `<div class="card" style="padding:10px 12px;background:${m.role === "user" ? "rgba(59,130,246,.10)" : "rgba(15,23,42,.5)"}"><b>${m.role === "user" ? "我" : "教练"}</b><div style="white-space:pre-wrap;margin-top:4px">${esc(m.content)}</div></div>`).join("") : `<div class="empty">问它：这个提示词为什么出不来角色？镜头和画风怎么拆标签？</div>`}
        </div>
        <div class="form-actions">
          <input id="ai-chat-input" placeholder="例如：帮我改这段提示词，让角色更稳定、背景更干净" style="flex:1;min-width:240px">
          <button class="primary" id="ai-chat-send">发送</button>
        </div>
      </div>
    </div>
  `;
  const saveBtn = $("#ai-save");
  if (saveBtn) saveBtn.addEventListener("click", async () => {
    const body = {
      base_url: $("#ai-base").value.trim(), model: $("#ai-model").value.trim(),
      temperature: parseFloat($("#ai-temp").value), max_tokens: parseInt($("#ai-tokens").value, 10),
    };
    const key = $("#ai-key").value.trim(); if (key) body.api_key = key;
    try {
      const r = await api("/api/ai/settings", { method: "PUT", body });
      toast("AI 设置已保存", "ok"); $("#ai-settings-msg").textContent = r.settings.configured ? "已配置" : "已保存（还缺 Key）";
      renderAI();
    } catch (e) { $("#ai-settings-msg").textContent = e.message; toast(e.message, "err"); }
  });
  $("#ai-test").addEventListener("click", async () => {
    $("#ai-settings-msg").textContent = "测试中…";
    try { const r = await api("/api/ai/test", { method: "POST" }); $("#ai-settings-msg").textContent = `连接成功：${r.reply || ""}`; toast("连接成功", "ok"); }
    catch (e) { $("#ai-settings-msg").textContent = e.message; toast(e.message, "err"); }
  });
  const clearBtn = $("#ai-clear-key");
  if (clearBtn) clearBtn.addEventListener("click", async () => {
    if (!confirm("确认清除已保存的 API Key？")) return;
    try { await api("/api/ai/settings", { method: "PUT", body: { clear_key: true } }); toast("已清除 Key", "ok"); renderAI(); }
    catch (e) { toast(e.message, "err"); }
  });
  const renderChat = () => {
    const el = $("#ai-chat-log"); if (!el) return;
    el.innerHTML = state.aiChat.length ? state.aiChat.map((m) => `<div class="card" style="padding:10px 12px;background:${m.role === "user" ? "rgba(59,130,246,.10)" : "rgba(15,23,42,.5)"}"><b>${m.role === "user" ? "我" : "教练"}</b><div style="white-space:pre-wrap;margin-top:4px">${esc(m.content)}</div></div>`).join("") : `<div class="empty">问它：这个提示词为什么出不来角色？镜头和画风怎么拆标签？</div>`;
    el.scrollTop = el.scrollHeight;
  };
  const sendChat = async () => {
    const input = $("#ai-chat-input"); const text = input.value.trim(); if (!text) return;
    state.aiChat.push({ role: "user", content: text }); input.value = ""; renderChat();
    try {
      const r = await api("/api/ai/chat", { method: "POST", body: { messages: state.aiChat } });
      state.aiChat.push({ role: "assistant", content: r.reply || "" }); renderChat();
    } catch (e) { state.aiChat.push({ role: "assistant", content: "请求失败：" + e.message }); renderChat(); toast(e.message, "err"); }
  };
  $("#ai-chat-send").addEventListener("click", sendChat);
  $("#ai-chat-input").addEventListener("keydown", (ev) => { if (ev.key === "Enter" && !ev.shiftKey) { ev.preventDefault(); sendChat(); } });
  $("#ai-chat-clear").addEventListener("click", () => { state.aiChat = []; renderChat(); });
}

async function renderKnowledge() {
  const data = await api("/api/knowledge");
  if (state.view !== "knowledge") return;
  const docs = data.docs || [];
  const vec = data.vector || {};
  const vecReady = !!(vec.chroma_available && vec.embedding && vec.embedding.available);
  $("#view").innerHTML = `
    <div class="card">
      <div class="card-title-row"><h2>知识库</h2><div class="actions"><span class="badge">${docs.length} 篇</span><span class="badge ${vecReady ? "ok" : "warn"}">${vecReady ? "Chroma + BGE" : "BM25 fallback"}</span></div></div>
      ${docs.length ? `<table class="table"><thead><tr><th>#</th><th>名称</th><th>分块</th><th>来源</th><th></th></tr></thead><tbody>
        ${docs.map((d) => `<tr><td>${d.id}</td><td>${esc(d.name)}</td><td>${d.chunk_count}</td><td class="muted small">${esc(d.source)}</td><td><button class="small-btn danger" data-k-del="${d.id}">删除</button></td></tr>`).join("")}
      </tbody></table>` : `<div class="empty">知识库为空。首次启动会内置 3 篇提示词/LoRA 参考文档。</div>`}
      <div style="border-top:1px solid var(--line);margin-top:14px;padding-top:14px">
        <h3>添加文档</h3>
        <label>标题</label><input id="k-name" placeholder="例如：角色出图规范">
        <label style="margin-top:8px">内容（支持粘贴 Markdown/TXT，或上传 .md/.txt）</label>
        <textarea id="k-content" style="min-height:140px" placeholder="导入提示词规范、角色设定、画风说明…"></textarea>
        <div class="form-actions">
          <label class="small-btn" style="display:inline-block;border:1px solid var(--line);border-radius:9px;padding:6px 10px;cursor:pointer">上传 .md / .txt<input type="file" id="k-file" accept=".md,.txt,text/plain,text/markdown" style="display:none"></label>
          <button class="primary" id="k-add">添加到知识库</button>
          <span class="muted" id="k-msg"></span>
        </div>
      </div>
    </div>`;
  $("#k-file").addEventListener("change", async (ev) => {
    const f = ev.target.files && ev.target.files[0]; if (!f) return;
    try { $("#k-content").value = await f.text(); if (!$("#k-name").value) $("#k-name").value = f.name.replace(/\.[^.]+$/, ""); $("#k-msg").textContent = "已读取 " + f.name; }
    catch (e) { toast("读取失败：" + e.message, "err"); }
  });
  $("#k-add").addEventListener("click", async () => {
    try {
      const r = await api("/api/knowledge", { method: "POST", body: { name: $("#k-name").value.trim(), content: $("#k-content").value.trim(), source: "manual" } });
      toast("已添加，分块 " + r.doc.chunk_count, "ok"); renderKnowledge();
    } catch (e) { $("#k-msg").textContent = e.message; toast(e.message, "err"); }
  });
  $$("#view [data-k-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("确认删除这篇知识库文档？")) return;
    try { await api("/api/knowledge/" + b.dataset.kDel, { method: "DELETE" }); toast("已删除", "ok"); renderKnowledge(); }
    catch (e) { toast(e.message, "err"); }
  }));
}

function _agentTraceHtml(run) {
  if (!run) return `<div class="empty">输入一个目标，例如：设计一组樱花树下、不同表情的横图提示词。</div>`;
  const trace = run.trace || [];
  const draft = run.draft || {};
  const created = trace.find((t) => t.action === "create_job" && t.observation && t.observation.job_id);
  return `
    <div class="kv">运行 #${run.id} · 状态 <span class="badge ${run.status === "enqueued" ? "ok" : (run.status === "completed" ? "ok" : "warn")}">${esc(run.status || "")}</span> · 模型 ${esc(run.model || "")}</div>
    <h3 style="margin-top:10px">步骤</h3>
    ${trace.length ? trace.map((t) => `<div class="card" style="margin-top:8px;padding:10px 12px"><div class="kv"><b>Step ${t.step} · ${esc(t.action || "")}</b>${t.ok === false ? ' <span class="badge err">失败</span>' : ""}</div>${t.thought ? `<div class="prompt" style="margin-top:4px">${esc(t.thought)}</div>` : ""}${t.args ? `<div class="meta" style="margin-top:4px">参数：${esc(JSON.stringify(t.args).slice(0, 400))}</div>` : ""}${t.observation ? `<details style="margin-top:6px"><summary class="muted small" style="cursor:pointer">查看 observation</summary><pre style="white-space:pre-wrap;font-size:12px">${esc(JSON.stringify(t.observation, null, 2).slice(0, 4000))}</pre></details>` : ""}</div>`).join("") : `<div class="muted">没有步骤记录</div>`}
    <h3 style="margin-top:12px">最终回答</h3>
    <div class="card" style="white-space:pre-wrap">${esc(run.final_text || "")}</div>
    ${(draft.prompts && draft.prompts.length) ? `<h3 style="margin-top:12px">任务草稿（需确认）</h3>
      <div class="card"><div class="kv">任务名：${esc(draft.name || "")} · 项目 #${esc(draft.project_id || "-")} · ${draft.prompts.length} 条</div>
      <textarea id="agent-draft-prompts" style="min-height:90px;margin-top:8px">${esc((draft.prompts || []).join("\n"))}</textarea>
      <div class="meta" style="margin-top:6px">参数：${esc(JSON.stringify(draft.params || {}))}</div>
      <div class="form-actions">${created ? `<button class="primary" id="agent-open-job" data-job-id="${created.observation.job_id}">查看任务 #${created.observation.job_id}</button>` : `<button class="primary" id="agent-enqueue" ${run.status === "enqueued" ? "disabled" : ""}>${run.status === "enqueued" ? "已提交" : "提交草稿到任务队列"}</button>`}<span class="muted" id="agent-enqueue-msg"></span></div></div>` : ""}
  `;
}

async function renderAgent() {
  await loadBase(true);
  const [runsData] = await Promise.all([api("/api/agent/runs").catch(() => ({ runs: [] }))]);
  if (state.view !== "agent") return;
  const projects = state.projects || [];
  const runs = runsData.runs || [];
  let aiCfg = { configured: false };
  try { aiCfg = (await api("/api/ai/settings")).settings || aiCfg; } catch (e) {}
  if (state.view !== "agent") return;
  const selProj = state.agentProject || (projects[0] && projects[0].id) || "";
  $("#view").innerHTML = `
    <div class="workbench-tabs"><button data-wb="manual">手动创作</button><button class="active" data-wb="agent">AI 自动化</button></div>
    <div class="card">
      <div class="card-title-row"><h2>AI 自动化</h2><span class="badge ${aiCfg.configured ? "ok" : "warn"}">${aiCfg.configured ? "LLM 已配置" : "LLM 未配置"}</span></div>
      <div class="kv">让 AI 查看项目并执行操作：新建任务、查/取消/重试任务、新建项目、补充知识库。</div>
      <label style="margin-top:10px">目标</label>
      <textarea id="agent-goal" placeholder="例如：设计一组樱花树下的横图提示词，包含 3 个不同表情，最后生成任务草稿">${esc(state.agentGoal || "")}</textarea>
      <div class="form-grid" style="margin-top:10px">
        <div><label>项目</label><select id="agent-project">${projects.map((p) => `<option value="${p.id}"${String(p.id) === String(selProj) ? " selected" : ""}>${esc(p.name)}</option>`).join("")}</select></div>
        <div><label>最大步数</label><input id="agent-steps" type="number" min="1" max="10" value="6"></div>
        <div class="check-row" style="grid-column:1/-1"><input type="checkbox" id="agent-allow" checked><label for="agent-allow">允许 AI 直接操作项目（创建/取消/重试任务、新建项目、添加知识）</label></div>
      </div>
      <div class="form-actions"><button class="primary" id="agent-run-btn" ${aiCfg.configured ? "" : "disabled"}>运行 Agent</button><span class="muted" id="agent-msg">${aiCfg.configured ? "" : "请先在「AI 设置」配置 LLM API"}</span></div>
      <div id="agent-output" style="margin-top:12px">${_agentTraceHtml(state.agentRun)}</div>
    </div>
    <div class="card">
      <div class="card-title-row"><h2>运行历史</h2><span class="badge">${runs.length} 条</span></div>
      ${runs.length ? `<table class="table"><thead><tr><th>#</th><th>目标</th><th>状态</th><th>时间</th><th></th></tr></thead><tbody>${runs.map((r) => `<tr><td>${r.id}</td><td>${esc(r.goal.slice(0, 60))}</td><td><span class="badge">${esc(r.status)}</span></td><td class="muted small">${fmtTime(r.created_at)}</td><td><div class="actions"><button class="small-btn" data-agent-open="${r.id}">查看</button><button class="small-btn danger" data-agent-del="${r.id}">删除</button></div></td></tr>`).join("")}</tbody></table>` : `<div class="empty">还没有 Agent 运行记录。</div>`}
    </div>`;
  const bindAgent = () => {
    const openJob = $("#agent-open-job");
    if (openJob) openJob.addEventListener("click", () => {
      state.selectedJob = parseInt(openJob.dataset.jobId, 10);
      setView("jobs");
    });
    const btn = $("#agent-enqueue");
    if (btn) btn.addEventListener("click", async () => {
      try {
        const msg = $("#agent-enqueue-msg"); msg.textContent = "提交中…";
        const r = await api(`/api/agent/runs/${state.agentRun.id}/enqueue`, { method: "POST" });
        toast("任务 #" + r.job_id + " 已入队", "ok"); state.agentRun.status = "enqueued"; state.selectedJob = r.job_id;
        setView("jobs");
      } catch (e) { const msg = $("#agent-enqueue-msg"); if (msg) msg.textContent = e.message; toast(e.message, "err"); }
    });
  };
  bindAgent();
  $$("#view [data-wb]").forEach((b) => b.addEventListener("click", () => setView(b.dataset.wb === "agent" ? "agent" : "dashboard")));
  $("#agent-run-btn").addEventListener("click", async () => {
    const goal = $("#agent-goal").value.trim(); if (!goal) { toast("请输入目标", "err"); return; }
    const btn = $("#agent-run-btn"), msg = $("#agent-msg"); btn.disabled = true; msg.textContent = "Agent 运行中（可能多步调用 LLM）…";
    state.agentGoal = goal; state.agentProject = $("#agent-project").value;
    try {
      const r = await api("/api/agent/run", { method: "POST", body: { goal, project_id: parseInt($("#agent-project").value, 10), max_steps: parseInt($("#agent-steps").value, 10) || 6, allow_execute: !!($("#agent-allow") && $("#agent-allow").checked) } });
      state.agentRun = r.run; toast("Agent 运行完成：" + r.run.status, "ok"); renderAgent();
    } catch (e) { msg.textContent = e.message; toast(e.message, "err"); }
    finally { if (btn) btn.disabled = false; }
  });
  $$("#view [data-agent-open]").forEach((b) => b.addEventListener("click", async () => {
    try { const r = await api("/api/agent/runs/" + b.dataset.agentOpen); state.agentRun = r.run; renderAgent(); }
    catch (e) { toast(e.message, "err"); }
  }));
  $$("#view [data-agent-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("确认删除这条 Agent 运行记录？")) return;
    try { await api("/api/agent/runs/" + b.dataset.agentDel, { method: "DELETE" }); if (state.agentRun && String(state.agentRun.id) === String(b.dataset.agentDel)) state.agentRun = null; toast("已删除", "ok"); renderAgent(); }
    catch (e) { toast(e.message, "err"); }
  }));
}

async function renderAPI() {
  const admin = state.me.role === "admin";
  let tokens = [];
  if (admin) {
    try { tokens = (await api("/api/tokens")).tokens || []; } catch (e) { tokens = []; }
  }
  await loadBase(true);
  if (state.view !== "api") return;
  const base = location.origin;
  const sample = `curl -X POST ${base}/api/jobs \\
  -H "Authorization: Bearer <API_TOKEN>" \\
  -H "Content-Type: application/json" \\
  -d '{"project_id": ${(state.projects[0] && state.projects[0].id) || 1}, "name": "api batch", "prompts": ["樱花树下的动漫少女"], "repeat": 2, "model": "auto"}'`;
  const poll = `curl -H "Authorization: Bearer <API_TOKEN>" ${base}/api/jobs/<JOB_ID>`;
  const search = `curl -X POST ${base}/api/knowledge/search \\
  -H "Authorization: Bearer <API_TOKEN>" \\
  -H "Content-Type: application/json" \\
  -d '{"query": "角色一致性", "top_k": 3}'`;
  const agent = `curl -X POST ${base}/api/agent/run \\
  -H "Authorization: Bearer <API_TOKEN>" \\
  -H "Content-Type: application/json" \\
  -d '{"goal": "设计樱花树下的横图提示词方案", "project_id": 1}'`;
  $("#view").innerHTML = `
    ${admin ? `<div class="card">
      <div class="card-title-row"><h2>API Token</h2><span class="badge">${tokens.length} 个</span></div>
      <div class="form-actions">
        <input id="tok-name" value="automation" placeholder="Token 名称" style="max-width:240px">
        <button class="primary" id="tok-create">创建 Token</button>
        <span class="muted" id="tok-msg"></span>
      </div>
      ${state.newToken ? `<div class="card" style="margin-top:10px"><div class="kv">新 Token（只显示这一次，请立即复制）</div><textarea id="tok-value" readonly style="min-height:70px;margin-top:6px">${esc(state.newToken)}</textarea><div class="form-actions"><button class="small-btn" id="tok-copy">复制</button></div></div>` : ""}
      ${tokens.length ? `<table class="table"><thead><tr><th>名称</th><th>前缀</th><th>创建</th><th>最近使用</th><th>状态</th><th></th></tr></thead><tbody>
        ${tokens.map((t) => `<tr><td>${esc(t.name)}</td><td class="muted small">${esc(t.prefix)}</td><td class="muted small">${fmtTime(t.created_at)}</td><td class="muted small">${t.last_used_at ? fmtTime(t.last_used_at) : "-"}</td><td><span class="badge ${t.active ? "ok" : "err"}">${t.active ? "启用" : "已撤销"}</span></td><td>${t.active ? `<button class="small-btn danger" data-tok-revoke="${t.id}">撤销</button>` : ""}</td></tr>`).join("")}
      </tbody></table>` : `<div class="empty">还没有 API Token。</div>`}
    </div>` : ""}
    <div class="card">
      <div class="card-title-row"><h2>自动化 API</h2><span class="badge">OpenAI-compatible workflow</span></div>
      <div class="kv">Base URL：<code>${esc(base)}</code>；认证：<code>Authorization: Bearer &lt;API_TOKEN&gt;</code> 或 <code>X-API-Key</code>。管理员在左侧创建 Token，外部脚本即可提交批量任务、轮询结果、下载图片。</div>
      <div class="grid-2" style="margin-top:10px">
        <div><div class="card-title-row"><h3>提交批量任务</h3><button class="small-btn" data-copy-curl="job">复制</button></div><pre class="code-block" id="curl-job">${esc(sample)}</pre></div>
        <div><div class="card-title-row"><h3>轮询任务</h3><button class="small-btn" data-copy-curl="poll">复制</button></div><pre class="code-block" id="curl-poll">${esc(poll)}</pre></div>
        <div><div class="card-title-row"><h3>知识库检索</h3><button class="small-btn" data-copy-curl="search">复制</button></div><pre class="code-block" id="curl-search">${esc(search)}</pre></div>
        <div><div class="card-title-row"><h3>运行 Agent</h3><button class="small-btn" data-copy-curl="agent">复制</button></div><pre class="code-block" id="curl-agent">${esc(agent)}</pre></div>
      </div>
      <div class="muted small" style="margin-top:10px">任务完成后：<code>GET /api/jobs/{id}</code> 的 item 会返回 <code>image_url</code>，带同一个 Bearer Token 下载即可。示例脚本：<code>scripts/automation_example.py</code>。</div>
    </div>
  `;
  const curlMap = { job: sample, poll, search, agent };
  $$("[data-copy-curl]").forEach((b) => b.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(curlMap[b.dataset.copyCurl] || ""); toast("已复制", "ok"); }
    catch (e) { toast("复制失败", "err"); }
  }));
  if (admin) {
    $("#tok-create").addEventListener("click", async () => {
      try {
        const r = await api("/api/tokens", { method: "POST", body: { name: $("#tok-name").value.trim() || "automation" } });
        state.newToken = r.token.token; toast("Token 已创建", "ok"); renderAPI();
      } catch (e) { $("#tok-msg").textContent = e.message; toast(e.message, "err"); }
    });
    const copyBtn = $("#tok-copy");
    if (copyBtn) copyBtn.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText($("#tok-value").value); toast("已复制 Token", "ok"); }
      catch (e) { toast("复制失败，请手动选择", "err"); }
    });
    $$("[data-tok-revoke]").forEach((b) => b.addEventListener("click", async () => {
      if (!confirm("确认撤销这个 Token？")) return;
      try { await api("/api/tokens/" + b.dataset.tokRevoke, { method: "DELETE" }); toast("已撤销", "ok"); renderAPI(); }
      catch (e) { toast(e.message, "err"); }
    }));
  }
}

async function renderJobs() {
  const data = await api("/api/jobs");
  if (state.view !== "jobs") return;
  const jobs = data.jobs || [];
  $("#view").innerHTML = `
    <div class="card">
      <div class="card-title-row"><h2>任务队列</h2><button class="small-btn" id="jobs-refresh">刷新</button></div>
      ${jobs.length ? `<table class="table"><thead><tr><th>#</th><th>任务</th><th>状态</th><th>进度</th><th>创建时间</th><th>操作</th></tr></thead><tbody>${jobs.map(jobRow).join("")}</tbody></table>` : `<div class="empty">暂无任务。回到工作台创建第一批。</div>`}
      <div class="job-detail" id="job-detail"></div>
    </div>
  `;
  $("#jobs-refresh").addEventListener("click", renderJobs);
  bindJobActions($("#view"));
  if (state.selectedJob) await loadSelectedJob(); else if (jobs[0] && !state.selectedJob) { state.selectedJob = jobs[0].id; await loadSelectedJob(); }
}

async function loadSelectedJob(retry = true) {
  const id = state.selectedJob;
  if (!id) return;
  const box = $("#job-detail");
  if (!box) return;
  try {
    const data = await api("/api/jobs/" + id);
    const j = data.job;
    const items = j.items || [];
    const active = ["queued", "running"].includes(j.status);
    box.innerHTML = `
      <div class="card-title-row"><h2>任务 #${j.id} · ${esc(j.name)}</h2><div class="actions">
        <span class="badge ${BADGE[j.status] || ""}">${STATUS[j.status] || j.status}</span>
        ${["failed", "completed_with_errors", "canceled"].includes(j.status) ? `<button class="small-btn" data-job-retry="${j.id}">重试失败项</button>` : ""}
        ${active ? `<button class="small-btn danger" data-job-cancel="${j.id}">取消任务</button>` : ""}
        <button class="small-btn danger" data-job-delete="${j.id}">删除任务</button>
        <a class="small-btn" style="color:#93c5fd;text-decoration:none;padding:6px 10px;border:1px solid var(--line);border-radius:9px" href="/api/jobs/${j.id}/export">导出 ZIP</a>
      </div></div>
      <div class="kv">项目：${esc(j.project_name || ("#" + j.project_id))} · 底模：${esc(j.model || "auto")}${j.model_family ? " / " + esc(j.model_family) : ""} · 角色：${esc(j.character_name || "-")} · LoRA：${esc(j.lora_name || "none")}${j.lora_source ? " (" + esc(j.lora_source) + ")" : ""} · 尺寸：${j.width}×${j.height} · 步数：${j.steps} · CFG：${j.cfg} · 种子：${j.seed_mode === "fixed" ? ("固定序列 " + j.base_seed) : "随机"} · 完成 ${j.done}/${j.total} · 失败 ${j.failed}</div>
      ${j.error ? `<div class="empty" style="color:#fca5a5">${esc(j.error)}</div>` : ""}
      <div>${items.map((it) => {
        const done = it.status === "done" && it.image_path;
        return `<div class="job-item">
          <div>${done ? `<img class="thumb" loading="lazy" src="/api/items/${it.id}/image" alt="item ${it.idx}">` : `<div class="thumb" style="aspect-ratio:3/2;display:grid;place-items:center;color:var(--muted);font-size:12px">${it.status === "running" ? "生成中…" : (STATUS[it.status] || it.status)}</div>`}</div>
          <div><div class="meta">#${it.idx + 1} · <span class="badge ${BADGE[it.status] || ""}">${STATUS[it.status] || it.status}</span> · seed ${it.seed}</div>
          <div class="prompt">${esc(it.prompt)}</div>
          ${it.error ? `<div class="meta" style="color:#fca5a5">${esc(it.error)}</div>` : ""}
          ${done ? `<div class="meta"><a style="color:#93c5fd" href="/api/items/${it.id}/image" download="job${j.id}_item${it.idx}.png">下载图片</a></div>` : ""}
          ${["failed", "canceled"].includes(it.status) ? `<div style="margin-top:6px"><button class="small-btn" data-item-retry="${j.id}:${it.idx}">重试这一条</button></div>` : ""}</div>
        </div>`;
      }).join("")}</div>
    `;
    bindJobActions(box);
    const viewerItems = items.filter((it) => it.status === "done" && it.image_path).map((it) => ({
      url: `/api/items/${it.id}/image`, prompt: it.prompt || "",
      meta: `job #${j.id} · item ${it.idx + 1} · seed ${it.seed}`,
      download: `job${j.id}_item${it.idx}.png`,
    }));
    box.querySelectorAll(".job-item img.thumb").forEach((img, i) => img.addEventListener("click", () => openViewer(viewerItems, i)));
    if (active && retry) {
      clearPoll();
      state.pollTimer = setTimeout(() => { if (state.view === "jobs" && state.selectedJob === id) loadSelectedJob(); }, 2000);
    }
  } catch (e) {
    box.innerHTML = `<div class="empty">${esc(e.message)}</div>`;
  }
}

async function renderGallery() {
  const [p] = await Promise.all([api("/api/projects")]);
  if (state.view !== "gallery") return;
  const params = new URLSearchParams({ limit: "120" });
  if (state.galleryReview) params.set("review_status", state.galleryReview);
  const g = await api("/api/gallery?" + params.toString());
  const items = g.items || [];
  const reviewLabel = { unreviewed: "待审核", approved: "已通过", rejected: "已淘汰" };
  $("#view").innerHTML = `
    <div class="card">
      <div class="card-title-row"><h2>项目图库</h2><div class="actions">
        <select id="g-review" style="width:auto;min-width:120px">
          <option value="">全部审核状态</option>
          <option value="unreviewed"${state.galleryReview === "unreviewed" ? " selected" : ""}>待审核</option>
          <option value="approved"${state.galleryReview === "approved" ? " selected" : ""}>已通过</option>
          <option value="rejected"${state.galleryReview === "rejected" ? " selected" : ""}>已淘汰</option>
        </select>
        <button class="small-btn" id="g-refresh">刷新</button>
      </div></div>
      ${items.length ? `<div class="gallery-grid">${items.map((it) => `
        <div class="gallery-item">
          <img loading="lazy" src="${it.image_url}" alt="item ${it.id}">
          <div class="cap">${esc(it.prompt)}</div>
          <div class="meta">${esc(it.project_name || "")} · ${esc(it.job_name || "")} · seed ${it.seed}</div>
          <div style="margin:8px 0"><span class="badge ${it.review_status === "approved" ? "ok" : (it.review_status === "rejected" ? "err" : "")}">${reviewLabel[it.review_status] || "待审核"}</span></div>
          <div class="actions">
            <button class="small-btn" data-review="approved" data-item-id="${it.id}">通过</button>
            <button class="small-btn danger" data-review="rejected" data-item-id="${it.id}">淘汰</button>
            <button class="small-btn danger" data-item-del="${it.id}">删除</button>
            <a class="small-btn" style="color:#93c5fd;text-decoration:none;padding:6px 10px;border:1px solid var(--line);border-radius:9px" href="${it.image_url}" download="studio_item_${it.id}.png">下载</a>
          </div>
        </div>`).join("")}</div>` : `<div class="empty">没有符合条件的图片。</div>`}
    </div>
  `;
  $("#g-refresh").addEventListener("click", renderGallery);
  $("#g-review").addEventListener("change", () => { state.galleryReview = $("#g-review").value; renderGallery(); });
  $$("#view [data-review]").forEach((b) => b.addEventListener("click", async () => {
    try {
      await api(`/api/items/${b.dataset.itemId}/review`, { method: "POST", body: { status: b.dataset.review } });
      toast(b.dataset.review === "approved" ? "已标记通过" : "已标记淘汰", "ok");
      renderGallery();
    } catch (e) { toast(e.message, "err"); }
  }));
  $$("#view [data-item-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("确认删除这张图片？任务记录会保留，但图片文件会被删除。")) return;
    try { await api("/api/items/" + b.dataset.itemDel, { method: "DELETE" }); toast("图片已删除", "ok"); renderGallery(); }
    catch (e) { toast(e.message, "err"); }
  }));
  $$("#view .gallery-item img").forEach((img, i) => img.addEventListener("click", () => openViewer(_galleryViewerItems(items), i)));
}

async function renderCharacters() {
  await loadBase(true);
  const data = await api("/api/characters");
  if (state.view !== "characters") return;
  const cards = data.characters || [];
  const admin = state.me.role === "admin";
  const loraOptions = (state.loras || []).map((n) => `<option value="${esc(n)}">${esc(n)}</option>`).join("");
  $("#view").innerHTML = `
    <div class="card">
      <div class="card-title-row"><h2>角色库</h2><div class="actions">
        <span class="badge">${cards.length} 个角色</span>
        ${admin ? `<button class="small-btn" id="char-sync">从插件同步</button><button class="small-btn" id="char-analyze-dataset">分析数据集</button>` : ""}
      </div></div>
      ${admin ? `<div class="card" style="margin-bottom:12px">
        <div class="card-title-row"><h3>从 LoRA 分析角色</h3><div class="actions"><button class="small-btn" id="char-open-lora">打开 LoRA 文件夹</button><button class="small-btn" id="char-go-models">去模型页</button></div></div>
        <div id="char-drop" class="dropzone" tabindex="0" style="margin-top:8px">
          <b>把 LoRA 文件拖到这里</b>，或者
          <label style="display:inline-block;padding:4px 10px;border:1px solid var(--line);border-radius:8px;cursor:pointer;color:#93c5fd">选择文件<input type="file" id="char-lora-file" accept=".safetensors,.ckpt,.pt,.pth,.bin" style="display:none"></label>
          <div class="muted small" id="char-drop-msg">支持 .safetensors；也可以直接分析本机已有 LoRA</div>
        </div>
        <div class="form-actions"><select id="char-lora-select" style="max-width:420px">${(state.loras || []).map((n) => `<option value="${esc(n)}">${esc(n)}</option>`).join("")}</select><button class="primary" id="char-lora-run">分析本机 LoRA</button></div>
        <div id="char-lora-result"></div>
      </div>` : ""}
      <div id="char-analysis" class="card" style="display:none;margin-bottom:12px"></div>
      ${cards.length ? `<div class="char-grid">${cards.map((c) => `
        <div class="char-card" data-char-card="${c.id}">
          <div class="char-images" style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:6px">${(c.images || []).map((im) => `<div style="position:relative"><img class="zoomable" src="${im.url}" alt="${esc(c.name)}" data-char-img="${im.id}" style="width:76px;height:76px;object-fit:cover;border-radius:8px">${admin ? `<button class="small-btn danger" data-char-img-del="${im.id}" data-card-id="${c.id}" style="position:absolute;top:-7px;right:-7px;padding:1px 6px">×</button>` : ""}</div>`).join("")}</div>
          <h3>${esc(c.name)}</h3>
          <div class="kv">别名：${esc(c.aliases || "-")}</div>
          <div class="prompt">${esc(c.prompt || "")}</div>
          <div class="kv">LoRA：${esc(c.lora || "none")} · 强度 ${c.lora_strength} · 家族：${esc(c.base_family || "auto")}${(c.lora && c.lora !== "none" && !state.loras.includes(c.lora)) ? ' <span class="badge warn">未安装</span>' : ""}</div>
          ${admin ? `<div class="actions" style="margin-top:8px"><button class="small-btn" data-char-edit="${c.id}">编辑</button><label class="small-btn" style="display:inline-block;cursor:pointer;border:1px solid var(--line);border-radius:8px;padding:6px 10px">添加图片<input type="file" data-char-file="${c.id}" accept="image/png,image/jpeg,image/webp,image/*" style="display:none"></label><button class="small-btn danger" data-char-del="${c.id}">删除</button></div>` : ""}
        </div>`).join("")}</div>` : `<div class="empty">角色库为空。管理员可以从插件同步、分析 LoRA 或分析数据集生成。</div>`}
    </div>
    ${admin ? `<div class="card"><h3 id="char-form-title">添加角色卡</h3>
      <form id="char-form"><div class="form-grid">
        <div><label>名称</label><input id="c-name" required placeholder="角色名"></div>
        <div><label>别名（逗号分隔）</label><input id="c-aliases" placeholder="别名1, 别名2"></div>
        <div><label>LoRA 文件</label><input id="c-lora" list="char-lora-list" placeholder="none"><datalist id="char-lora-list">${loraOptions}</datalist></div>
        <div><label>LoRA 强度</label><input id="c-strength" type="number" step="0.05" value="0.8"></div>
        <div><label>底模家族</label><select id="c-family"><option value="">自动</option><option>Illustrious</option><option>SDXL</option><option>Anima</option><option>SD1.5</option></select></div>
        <div class="wide"><label>角色提示词</label><textarea id="c-prompt" placeholder="角色身份、发型、瞳色、服装基础标签"></textarea></div>
        <div class="wide"><label>负向提示词</label><textarea id="c-negative"></textarea></div>
      </div><div class="form-actions"><button type="submit" class="primary" id="char-submit">添加角色卡</button><button type="button" class="small-btn" id="char-cancel" style="display:none">取消编辑</button><span class="muted" id="c-msg"></span></div></form>
    </div>` : ""}
  `;
  const analysis = $("#char-analysis");
  const showAnalysis = (html) => { analysis.style.display = "block"; analysis.innerHTML = html; };
  const fillForm = (c) => {
    $("#c-name").value = c.name || "";
    $("#c-aliases").value = c.aliases || "";
    $("#c-lora").value = c.lora || "none";
    $("#c-strength").value = c.lora_strength != null ? c.lora_strength : 0.8;
    $("#c-family").value = ["Anima", "Illustrious", "SDXL", "SD1.5"].includes(c.base_family) ? c.base_family : "";
    $("#c-prompt").value = c.prompt || "";
    $("#c-negative").value = c.negative || "";
  };
  const startEdit = (id) => {
    const c = cards.find((x) => String(x.id) === String(id));
    if (!c) return;
    state.editingCharacter = c.id;
    fillForm(c);
    $("#char-form-title").textContent = "编辑角色卡 · " + c.name;
    $("#char-submit").textContent = "保存修改";
    $("#char-cancel").style.display = "";
    $("#char-form").scrollIntoView({ behavior: "smooth", block: "start" });
  };
  const resetForm = () => {
    state.editingCharacter = null;
    const f = $("#char-form");
    if (f) f.reset();
    if ($("#char-form-title")) $("#char-form-title").textContent = "添加角色卡";
    if ($("#char-submit")) $("#char-submit").textContent = "添加角色卡";
    if ($("#char-cancel")) $("#char-cancel").style.display = "none";
  };
  $$("#view [data-char-edit]").forEach((b) => b.addEventListener("click", () => startEdit(b.dataset.charEdit)));
  $$("#view [data-char-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("确认删除这张角色卡？")) return;
    try { await api("/api/characters/" + b.dataset.charDel, { method: "DELETE" }); toast("已删除", "ok"); renderCharacters(); }
    catch (e) { toast(e.message, "err"); }
  }));
  const syncBtn = $("#char-sync");
  if (syncBtn) syncBtn.addEventListener("click", async () => {
    try { const r = await api("/api/characters/sync", { method: "POST" }); toast("已同步，新增 " + (r.inserted || 0) + " 个角色", "ok"); renderCharacters(); }
    catch (e) { toast(e.message, "err"); }
  });
  const runLoraAnalysis = async (loraName) => {
    if (!loraName) return;
    const box = $("#char-lora-result");
    if (box) box.innerHTML = `<div class="muted small">分析中…</div>`;
    try {
      const r = await api("/api/characters/analyze-lora", { method: "POST", body: { lora_name: loraName } });
      const list = r.candidates || [];
      const md = r.metadata || {};
      box.innerHTML = `
        <div class="kv" style="margin-top:8px">${esc(md.title || r.lora_name)} · ${esc(md.base_family || "未知家族")} · dim ${md.network_dim || "-"} / alpha ${md.network_alpha || "-"} · 推荐强度 ${md.recommended_strength || "-"}</div>
        <div class="muted small">${(r.notes || []).map(esc).join("；")}</div>
        <div class="scroll-box" style="margin-top:8px">${list.map((c) => `<div class="kv"><b>${esc(c.name)}</b> · ${esc(c.lora || "none")} · ${esc(c.base_family || "auto")}<div class="muted small">${esc(c.prompt || "")}</div></div>`).join("")}</div>
        <div class="form-actions"><button class="primary" id="ca-save-new">导入新角色（跳过已有 ${list.length} 个）</button><button class="small-btn" id="ca-save-overwrite">覆盖导入</button></div>`;
      const save = async (overwrite) => {
        try {
          const x = await api("/api/characters/analyze-lora", { method: "POST", body: { lora_name: loraName, save: true, overwrite } });
          const n = x.saved || {};
          toast(`分析完成：新增 ${n.created || 0}，更新 ${n.updated || 0}，跳过 ${n.skipped || 0}`, "ok");
          renderCharacters();
        } catch (e) { toast(e.message, "err"); }
      };
      $("#ca-save-new").addEventListener("click", () => save(false));
      $("#ca-save-overwrite").addEventListener("click", () => save(true));
    } catch (e) { if (box) box.innerHTML = `<div class="empty">${esc(e.message)}</div>`; toast(e.message, "err"); }
  };
  const uploadLoraForAnalysis = (file) => {
    if (!file) return;
    if (!/\.(safetensors|ckpt|pt|pth|bin)$/i.test(file.name)) { toast("请拖入 LoRA 模型文件", "err"); return; }
    const msg = $("#char-drop-msg");
    const xhr = new XMLHttpRequest();
    xhr.open("POST", `/api/models/import?kind=lora&filename=${encodeURIComponent(file.name)}`, true);
    xhr.upload.onprogress = (ev) => { if (msg) msg.textContent = ev.lengthComputable ? `上传中 ${Math.round(ev.loaded / ev.total * 100)}%` : "上传中…"; };
    xhr.onerror = () => { if (msg) msg.textContent = "上传失败"; toast("LoRA 上传失败", "err"); };
    xhr.onload = async () => {
      try {
        const data = JSON.parse(xhr.responseText || "{}");
        if (xhr.status >= 400) throw new Error(data.detail || ("HTTP " + xhr.status));
        if (msg) msg.textContent = "已上传并分析：" + data.name;
        await loadBase(true);
        const sel = $("#char-lora-select");
        if (sel && ![...sel.options].some((o) => o.value === data.name)) {
          const opt = document.createElement("option"); opt.value = data.name; opt.textContent = data.name; sel.appendChild(opt);
        }
        if (sel) sel.value = data.name;
        await runLoraAnalysis(data.name);
      } catch (e) { if (msg) msg.textContent = e.message; toast(e.message, "err"); }
    };
    xhr.send(file);
    if (msg) msg.textContent = "上传中…";
  };
  const drop = $("#char-drop");
  if (drop) {
    ["dragenter", "dragover"].forEach((evt) => drop.addEventListener(evt, (ev) => { ev.preventDefault(); ev.stopPropagation(); drop.classList.add("dragover"); }));
    ["dragleave", "dragend"].forEach((evt) => drop.addEventListener(evt, (ev) => { ev.preventDefault(); drop.classList.remove("dragover"); }));
    drop.addEventListener("drop", (ev) => {
      ev.preventDefault(); ev.stopPropagation(); drop.classList.remove("dragover");
      const files = ev.dataTransfer && ev.dataTransfer.files;
      if (files && files.length) uploadLoraForAnalysis(files[0]);
    });
    drop.addEventListener("click", (ev) => { if (ev.target.tagName !== "INPUT" && ev.target.tagName !== "LABEL") $("#char-lora-file").click(); });
    $("#char-lora-file").addEventListener("change", (ev) => uploadLoraForAnalysis(ev.target.files[0]));
  }
  const loraRun = $("#char-lora-run");
  if (loraRun) loraRun.addEventListener("click", () => runLoraAnalysis($("#char-lora-select").value));
  const openLora = $("#char-open-lora");
  if (openLora) openLora.addEventListener("click", async () => {
    try { const r = await api("/api/models/open-folder?kind=lora", { method: "POST" }); toast("已打开：" + r.path, "ok"); }
    catch (e) { toast(e.message, "err"); }
  });
  const goModels = $("#char-go-models");
  if (goModels) goModels.addEventListener("click", () => setView("models"));
  // Character card images: view / delete / upload
  $$("#view [data-char-img]").forEach((img) => img.addEventListener("click", () => {
    const cardId = img.closest("[data-char-card]")?.dataset.charCard;
    const c = cards.find((x) => String(x.id) === String(cardId));
    if (!c) return;
    const items = (c.images || []).map((im) => ({ url: im.url, prompt: c.prompt || "", meta: c.name + " · " + im.filename, download: im.filename }));
    const idx = (c.images || []).findIndex((im) => String(im.id) === String(img.dataset.charImg));
    openViewer(items, idx >= 0 ? idx : 0);
  }));
  $$("#view [data-char-img-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("确认删除这张角色图片？")) return;
    try { await api(`/api/characters/${b.dataset.cardId}/images/${b.dataset.charImgDel}`, { method: "DELETE" }); toast("图片已删除", "ok"); renderCharacters(); }
    catch (e) { toast(e.message, "err"); }
  }));
  const uploadCharImage = async (cardId, file) => {
    if (!file) return;
    if (!/^image\//.test(file.type) && !/\.(png|jpe?g|webp)$/i.test(file.name)) { toast("请选择图片文件", "err"); return; }
    try {
      await api(`/api/characters/${cardId}/images`, { method: "POST", body: { filename: file.name, image_base64: await _b64(file) } });
      toast("角色图片已添加", "ok"); renderCharacters();
    } catch (e) { toast(e.message, "err"); }
  };
  $$("#view [data-char-file]").forEach((inp) => inp.addEventListener("change", (ev) => uploadCharImage(inp.dataset.charFile, ev.target.files[0])));
  $$("#view [data-char-card]").forEach((cardEl) => {
    cardEl.addEventListener("dragover", (ev) => { if (ev.dataTransfer && [...ev.dataTransfer.types].includes("Files")) ev.preventDefault(); });
    cardEl.addEventListener("drop", async (ev) => {
      const f = ev.dataTransfer && ev.dataTransfer.files && ev.dataTransfer.files[0];
      if (!f) return;
      if (/\.(safetensors|ckpt|pt|pth|bin)$/i.test(f.name)) { ev.preventDefault(); const dropEl = $("#char-drop"); if (dropEl) dropEl.scrollIntoView({ behavior: "smooth" }); uploadLoraForAnalysis(f); return; }
      if (/^image\//.test(f.type) || /\.(png|jpe?g|webp)$/i.test(f.name)) { ev.preventDefault(); uploadCharImage(cardEl.dataset.charCard, f); }
    });
  });
  const dsBtn = $("#char-analyze-dataset");
  if (dsBtn) dsBtn.addEventListener("click", async () => {
    try {
      const ds = await api("/api/datasets");
      const list = ds.datasets || [];
      if (!list.length) { showAnalysis(`<div class="empty">还没有数据集</div>`); return; }
      showAnalysis(`<h3>分析数据集</h3><div class="form-actions"><select id="ca-dataset" style="max-width:360px">${list.map((d) => `<option value="${d.id}">${esc(d.name)}（${d.image_count} 张）</option>`).join("")}</select><button class="primary" id="ca-ds-run">分析</button><span class="muted" id="ca-ds-msg"></span></div><div id="ca-ds-result"></div>`);
      $("#ca-ds-run").addEventListener("click", async () => {
        $("#ca-ds-msg").textContent = "分析中…";
        try {
          const r = await api("/api/characters/analyze-dataset", { method: "POST", body: { dataset_id: parseInt($("#ca-dataset").value, 10) } });
          $("#ca-ds-msg").textContent = "";
          $("#ca-ds-result").innerHTML = `<div class="muted small">${(r.notes || []).map(esc).join("；") || "已根据数据集标注生成角色草稿"}</div><div class="form-actions"><button class="small-btn" id="ca-ds-fill">填入下方表单</button></div>`;
          $("#ca-ds-fill").addEventListener("click", () => { resetForm(); fillForm(r.candidate); $("#char-form").scrollIntoView({ behavior: "smooth", block: "start" }); toast("已填入，确认后可保存", "ok"); });
        } catch (e) { $("#ca-ds-msg").textContent = e.message; toast(e.message, "err"); }
      });
    } catch (e) { toast(e.message, "err"); }
  });
  const f = $("#char-form");
  if (f) f.addEventListener("submit", async (ev) => {
    ev.preventDefault();
    const body = {
      name: $("#c-name").value.trim(), aliases: $("#c-aliases").value.trim(), prompt: $("#c-prompt").value.trim(),
      negative: $("#c-negative").value.trim(), lora: $("#c-lora").value.trim() || "none",
      lora_strength: parseFloat($("#c-strength").value) || 0.8, base_family: $("#c-family").value,
    };
    try {
      if (state.editingCharacter) await api("/api/characters/" + state.editingCharacter, { method: "PUT", body });
      else await api("/api/characters", { method: "POST", body });
      toast(state.editingCharacter ? "角色已更新" : "角色已添加", "ok");
      resetForm(); renderCharacters();
    } catch (e) { $("#c-msg").textContent = e.message; toast(e.message, "err"); }
  });
  const cancelBtn = $("#char-cancel");
  if (cancelBtn) cancelBtn.addEventListener("click", () => { resetForm(); });
}

async function renderModels() {
  const data = await api("/api/models");
  if (state.view !== "models") return;
  state.models = data.models || []; state.autoModel = data.auto || null; state.loras = data.loras || [];
  const ms = state.models;
  $("#view").innerHTML = `
    <div class="card">
      <div class="card-title-row"><h2>本机底模</h2><div class="actions"><span class="badge">${ms.length} 个可用</span><button class="small-btn" id="m-selfcheck">运行环境自检</button><button class="small-btn" id="m-refresh">重新扫描</button></div></div>
      <div class="kv">自动：<b>${esc(state.autoModel || "未检测到底模")}</b>${ms.length ? ` · ${ms.length} 个底模` : ""}</div>
      <div class="muted small">采样器 ${ (state.samplers || []).length } 个 · 调度器 ${ (state.schedulers || []).length } 个 · Anima 组件 ${ state.anima && state.anima.ok ? "就绪" : "不完整" }</div>
      <div id="m-selfcheck-out" class="card scroll-box" style="display:none;margin-top:10px;white-space:pre-wrap;font-size:12px;line-height:1.55"></div>
      ${ms.length ? `<div class="char-grid" style="margin-top:12px">${ms.map((m) => `<div class="char-card"><h3>${esc(m.name)}</h3><div class="kv">家族：${esc(m.family)}</div><div class="prompt">推荐：${m.profile.width}×${m.profile.height} · ${m.profile.steps} 步 · CFG ${m.profile.cfg} · ${esc(m.profile.sampler_name)}/${esc(m.profile.scheduler)} · hires ${m.profile.hires_scale}/${m.profile.hires_denoise}</div>${m.name === state.autoModel ? `<span class="badge ok">自动首选</span>` : ""}</div>`).join("")}</div>` : `<div class="empty">未检测到底模。请安装任意本地 checkpoint 后重启 ComfyUI 再刷新。</div>`}
    </div>
    <div class="card"><h3>LoRA 资产</h3>${state.loras.length ? `<div class="actions">${state.loras.map((n) => `<span class="badge purple">${esc(n)}</span>`).join("")}</div>` : `<div class="empty">未检测到 LoRA；不影响基础出图。</div>`}</div>
  `;
  $("#m-refresh").addEventListener("click", renderModels);
  $("#m-selfcheck").addEventListener("click", async () => {
    const box = $("#m-selfcheck-out"); box.style.display = "block"; box.textContent = "自检中…";
    try {
      const r = await api("/api/runtime/selfcheck");
      box.textContent = (r.checks || []).map((c) => `${c.ok ? "✅" : (c.level === "critical" ? "❌" : "⚠️")} ${c.label}：${c.detail}`).join("\n");
    } catch (e) { box.textContent = e.message; }
  });
}

async function renderDatasets() {
  await loadBase(true);
  const data = await api("/api/datasets");
  if (state.view !== "datasets") return;
  const dss = data.datasets || [];
  const baseOpts = (state.models || []).map((m) => `<option value="${esc(m.name)}">${esc(m.name)} · ${esc(m.family)}</option>`).join("")
    + ((state.anima && state.anima.ok) ? `<option value="Anima">Anima · ${esc(state.anima.unet)}</option>` : "");
  $("#view").innerHTML = `
    <div class="card">
      <div class="card-title-row"><h2>LoRA 数据集</h2><span class="badge">${dss.length} 个数据集</span></div>
      ${dss.length ? `<div class="char-grid" style="margin-top:10px">
        ${dss.map((d) => `<div class="char-card" style="${state.selectedDataset === d.id ? "border-color:rgba(147,197,253,.7)" : ""}">
          ${d.cover_url ? `<img loading="lazy" src="${d.cover_url}" alt="${esc(d.name)}" style="width:100%;height:120px;object-fit:cover;border-radius:8px;cursor:pointer" data-ds-open="${d.id}">` : `<div class="empty" style="height:120px;display:flex;align-items:center;justify-content:center;cursor:pointer" data-ds-open="${d.id}">暂无预览图</div>`}
          <h3 style="margin-top:8px">${esc(d.name)}</h3>
          <div class="kv">${esc(d.training_type)} · ${d.image_count} 张 · ${d.caption_count}/${d.image_count} 已标注</div>
          <div class="muted small">${esc(d.base_model || "未选底模")}</div>
          <div class="actions" style="margin-top:8px"><button class="small-btn" data-ds-open="${d.id}">打开</button><button class="small-btn danger" data-ds-del="${d.id}">删除</button></div>
        </div>`).join("")}
      </div>` : `<div class="empty">还没有数据集。</div>`}
      <div style="border-top:1px solid var(--line);margin-top:14px;padding-top:14px">
        <h3>新建数据集</h3>
        <form id="ds-form"><div class="form-grid">
          <div><label>名称</label><input id="ds-name" required placeholder="例如：我的角色 v1"></div>
          <div><label>训练方向</label><select id="ds-type"><option value="character">角色</option><option value="style">画风</option><option value="object">物品</option></select></div>
          <div><label>主题名</label><input id="ds-subject" value="我的角色"></div>
          <div><label>触发词</label><input id="ds-trigger" value="ohwx subject"></div>
          <div><label>训练底模</label><select id="ds-base">${baseOpts}</select></div>
          <div class="wide"><label>补充说明（可选）</label><input id="ds-notes" placeholder="例如：日系赛璐璐，干净线条，柔和上色"></div>
        </div><div class="form-actions"><button type="submit" class="primary">创建数据集</button><span class="muted" id="ds-msg"></span></div></form>
      </div>
    </div>
    <div class="card" id="ds-detail"><div class="empty">选择上方数据集，或新建一个开始。</div></div>
  `;
  $("#ds-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try {
      const r = await api("/api/datasets", { method: "POST", body: {
        name: $("#ds-name").value.trim(), training_type: $("#ds-type").value,
        subject: $("#ds-subject").value.trim(), trigger_word: $("#ds-trigger").value.trim(),
        base_model: $("#ds-base").value, style_notes: $("#ds-notes").value.trim(),
      }});
      state.selectedDataset = r.dataset.id; toast("数据集已创建", "ok"); renderDatasets();
    } catch (e) { $("#ds-msg").textContent = e.message; toast(e.message, "err"); }
  });
  $$("#view [data-ds-open]").forEach((b) => b.addEventListener("click", () => { state.selectedDataset = parseInt(b.dataset.dsOpen, 10); renderDatasetDetail(); }));
  $$("#view [data-ds-del]").forEach((b) => b.addEventListener("click", async () => {
    const did = b.dataset.dsDel;
    if (!confirm("确认删除这个数据集？图片、标注和训练准备文件都会被删除。")) return;
    try {
      await api("/api/datasets/" + did, { method: "DELETE" });
      if (String(state.selectedDataset) === String(did)) state.selectedDataset = null;
      toast("数据集已删除", "ok"); renderDatasets();
    } catch (e) { toast(e.message, "err"); }
  }));
  if (!state.selectedDataset && dss.length) state.selectedDataset = dss[0].id;
  if (state.selectedDataset) await renderDatasetDetail();
}

function _b64(file) {
  return new Promise((resolve, reject) => {
    const r = new FileReader();
    r.onload = () => resolve(String(r.result || ""));
    r.onerror = () => reject(new Error("读取文件失败"));
    r.readAsDataURL(file);
  });
}

async function renderDatasetDetail() {
  const id = state.selectedDataset;
  const box = $("#ds-detail");
  if (!id || !box) return;
  const d = await api("/api/datasets/" + id);
  if (state.view !== "datasets" || state.selectedDataset !== id) return;
  const ds = d.dataset;
  const imgs = ds.images || [];
  const baseOpts = (state.models || []).map((m) => `<option value="${esc(m.name)}"${m.name === ds.base_model ? " selected" : ""}>${esc(m.name)}</option>`).join("")
    + ((state.anima && state.anima.ok) ? `<option value="Anima"${ds.base_model === "Anima" || ds.base_model === state.anima.unet ? " selected" : ""}>Anima · ${esc(state.anima.unet)}</option>` : "");
  box.innerHTML = `
    <div class="card-title-row"><h2>数据集 #${ds.id} · ${esc(ds.name)}</h2><div class="actions"><span class="badge">${esc(ds.training_type)}</span><span class="badge">${ds.caption_count}/${ds.image_count} 已标注</span><button class="small-btn" id="ds-open-images">打开图片文件夹</button><button class="small-btn" id="ds-open-training">打开训练文件夹</button><button class="small-btn danger" id="ds-delete">删除数据集</button></div></div>
    <div class="form-grid">
      <div><label>主题名</label><input id="dd-subject" value="${esc(ds.subject)}"></div>
      <div><label>触发词</label><input id="dd-trigger" value="${esc(ds.trigger_word)}"></div>
      <div><label>训练底模</label><select id="dd-base">${baseOpts || `<option value="">未检测到底模</option>`}</select></div>
      <div><label>方向</label><select id="dd-type"><option value="character"${ds.training_type === "character" ? " selected" : ""}>角色</option><option value="style"${ds.training_type === "style" ? " selected" : ""}>画风</option><option value="object"${ds.training_type === "object" ? " selected" : ""}>物品</option></select></div>
      <div class="wide"><label>补充说明</label><input id="dd-notes" value="${esc(ds.style_notes || "")}"></div>
    </div>
    <div class="form-actions"><button class="small-btn" id="dd-save">保存设置</button><span class="muted small">图片目录：${esc(ds.output_dir ? ds.output_dir.replace(/\\training$/, "\\images") : "")}</span></div>
    <div id="ds-dropzone" class="dropzone" tabindex="0">
      <div style="font-size:28px;line-height:1">🖼️</div>
      <div><b>拖拽图片到这里</b>，或
        <label style="display:inline-block;padding:4px 10px;border:1px solid var(--line);border-radius:8px;cursor:pointer;color:#93c5fd">选择图片<input type="file" id="ds-files" multiple accept="image/png,image/jpeg,image/webp,image/*" style="display:none"></label>
        <label style="display:inline-block;padding:4px 10px;margin-left:6px;border:1px solid var(--line);border-radius:8px;cursor:pointer;color:#93c5fd">选择图片文件夹<input type="file" id="ds-dir" webkitdirectory multiple style="display:none"></label>
      </div>
      <div class="muted small">支持 PNG / JPG / WEBP，可一次多张，单张不超过 30MB</div>
      <div class="muted small" id="ds-upload-msg"></div>
      <div class="progress" id="ds-upload-progress" style="display:none;width:min(360px,80%);margin-top:4px"><i style="width:0%"></i></div>
    </div>
    <div class="form-actions" style="margin-top:10px">
      <select id="ds-provider" style="max-width:230px"><option value="auto">自动（WD14 → 视觉 API → 模板）</option><option value="wd14">WD14 本地标注</option><option value="vision">视觉 API 标注</option><option value="template">模板兜底</option></select>
      <button class="small-btn" id="ds-caption-all">AI 自动标注全部</button>
      <button class="small-btn" id="ds-validate">校验数据集</button>
      <button class="small-btn" id="ds-plan">生成训练计划</button>
      <button class="small-btn" id="ds-prepare">准备训练文件</button>
      <button class="small-btn" id="ds-train-selfcheck">训练环境自检</button>
      <button class="small-btn primary" id="ds-train-start">开始训练</button>
      <button class="small-btn" id="ds-train-status">刷新训练状态</button>
    </div>
    <div id="ds-output" class="card" style="margin-top:10px;display:none;white-space:pre-wrap;font-size:12px;line-height:1.5"></div>
    ${imgs.length ? `<div class="gallery-grid" style="margin-top:14px">${imgs.map((im) => `
      <div class="gallery-item">
        <img class="zoomable" loading="lazy" src="${im.url}" alt="${esc(im.filename)}" data-ds-img="${im.id}">
        <div class="meta">${esc(im.filename)} · ${esc(im.caption_source || "未标注")}</div>
        <textarea id="cap-${im.id}" style="min-height:80px;margin-top:6px;font-size:12px" placeholder="输入标注，触发词会自动加在前面">${esc(im.caption)}</textarea>
        <div class="actions" style="margin-top:6px"><button class="small-btn" data-cap-save="${im.id}">保存标注</button><button class="small-btn" data-cap-auto="${im.id}">自动标注</button><button class="small-btn danger" data-img-del="${im.id}">删除图片</button></div>
      </div>`).join("")}</div>` : `<div class="empty">还没有图片，先上传 15–30 张同一角色/主体的图片。</div>`}
  `;
  const out = (text) => { const el = $("#ds-output"); el.style.display = "block"; el.textContent = typeof text === "string" ? text : JSON.stringify(text, null, 2); };
  const uploadFiles = async (files) => {
    if (!files || !files.length) return;
    const list = Array.from(files).filter((f) => /^image\//.test(f.type) || /\.(png|jpe?g|webp)$/i.test(f.name));
    if (!list.length) { toast("请选择图片文件（PNG/JPG/WEBP）", "err"); return; }
    const msg = $("#ds-upload-msg"), bar = $("#ds-upload-progress"), fill = bar ? bar.querySelector("i") : null;
    if (bar) [bar.style.display = "block", fill.style.width = "0%"];
    let ok = 0; const errors = [];
    for (let i = 0; i < list.length; i++) {
      const f = list[i];
      if (msg) msg.textContent = `上传中 ${i + 1}/${list.length}：${f.name}`;
      if (fill) fill.style.width = Math.round((i / list.length) * 100) + "%";
      try {
        const b64 = await _b64(f);
        await api(`/api/datasets/${id}/images`, { method: "POST", body: { filename: f.name, image_base64: b64 } });
        ok++;
      } catch (e) { errors.push(f.name + "：" + e.message); }
    }
    if (fill) fill.style.width = "100%";
    if (msg) msg.textContent = `完成：成功 ${ok}，失败 ${errors.length}`;
    toast(`上传完成：成功 ${ok}，失败 ${errors.length}`, errors.length ? "err" : "ok");
    state.lastUploadErrors = errors;
    if (errors.length) console.warn("upload errors", errors);
    renderDatasetDetail();
  };
  $("#ds-files").addEventListener("change", (ev) => uploadFiles(ev.target.files));
  $("#ds-dir").addEventListener("change", (ev) => uploadFiles(ev.target.files));
  $("#ds-open-images").addEventListener("click", async () => {
    try { const r = await api(`/api/datasets/${id}/open-folder?target=images`, { method: "POST" }); toast("已打开：" + r.path, "ok"); }
    catch (e) { toast(e.message, "err"); }
  });
  $("#ds-open-training").addEventListener("click", async () => {
    try { const r = await api(`/api/datasets/${id}/open-folder?target=training`, { method: "POST" }); toast("已打开：" + r.path, "ok"); }
    catch (e) { toast(e.message, "err"); }
  });
  const dz = $("#ds-dropzone");
  ["dragenter", "dragover"].forEach((evt) => dz.addEventListener(evt, (ev) => { ev.preventDefault(); ev.stopPropagation(); dz.classList.add("dragover"); }));
  ["dragleave", "dragend"].forEach((evt) => dz.addEventListener(evt, (ev) => { ev.preventDefault(); dz.classList.remove("dragover"); }));
  dz.addEventListener("drop", (ev) => {
    ev.preventDefault(); ev.stopPropagation(); dz.classList.remove("dragover");
    const files = ev.dataTransfer && ev.dataTransfer.files;
    if (files && files.length) uploadFiles(files);
  });
  dz.addEventListener("keydown", (ev) => { if (ev.key === "Enter" || ev.key === " ") { ev.preventDefault(); $("#ds-files").click(); } });
  $("#dd-save").addEventListener("click", async () => {
    try {
      await api("/api/datasets/" + id, { method: "PUT", body: {
        subject: $("#dd-subject").value.trim(), trigger_word: $("#dd-trigger").value.trim(),
        base_model: $("#dd-base").value, training_type: $("#dd-type").value, style_notes: $("#dd-notes").value.trim(),
      }});
      toast("数据集设置已保存", "ok");
    } catch (e) { toast(e.message, "err"); }
  });
  box.querySelectorAll("[data-cap-save]").forEach((b) => b.addEventListener("click", async () => {
    const iid = b.dataset.capSave;
    try {
      await api(`/api/datasets/${id}/images/${iid}`, { method: "PUT", body: { caption: $("#cap-" + iid).value } });
      toast("标注已保存", "ok");
    } catch (e) { toast(e.message, "err"); }
  }));
  box.querySelectorAll("[data-cap-auto]").forEach((b) => b.addEventListener("click", async () => {
    const iid = b.dataset.capAuto;
    try {
      out("正在自动标注…");
      const provider = $("#ds-provider") ? $("#ds-provider").value : "auto";
      const r = await api(`/api/datasets/${id}/images/${iid}/caption`, { method: "POST", body: { provider, style: "tags" } });
      $("#cap-" + iid).value = r.image.caption;
      toast("自动标注完成", "ok"); renderDatasetDetail();
    } catch (e) { out(e.message); toast(e.message, "err"); }
  }));
  $("#ds-caption-all").addEventListener("click", async () => {
    out("正在自动标注全部图片（WD14 本地模型，可能需要一些时间）…");
    try {
      const provider = $("#ds-provider") ? $("#ds-provider").value : "auto";
      const r = await api(`/api/datasets/${id}/caption-all`, { method: "POST", body: { provider, style: "tags", overwrite: false } });
      out(`自动标注完成：成功 ${r.done}，失败 ${(r.failed || []).length}\n` + JSON.stringify(r.failed || [], null, 2));
      toast("自动标注完成", "ok"); renderDatasetDetail();
    } catch (e) { out(e.message); toast(e.message, "err"); }
  });
  $("#ds-validate").addEventListener("click", async () => {
    try { const r = await api(`/api/datasets/${id}/validate`); out(r); } catch (e) { out(e.message); }
  });
  $("#ds-plan").addEventListener("click", async () => {
    out("正在生成训练计划…");
    try { const r = await api(`/api/datasets/${id}/plan`, { method: "POST" }); state.datasetPlan = r.plan; out(r.plan); } catch (e) { out(e.message); toast(e.message, "err"); }
  });
  $("#ds-prepare").addEventListener("click", async () => {
    out("正在准备标注、配置文件与启动脚本…");
    try { const r = await api(`/api/datasets/${id}/prepare`, { method: "POST" }); out(r.result); } catch (e) { out(e.message); toast(e.message, "err"); }
  });
  $("#ds-train-selfcheck").addEventListener("click", async () => {
    out("正在检查训练环境（ComfyUI 目录、sd-scripts、显卡、底模、数据集、输出目录）…");
    try { const r = await api(`/api/datasets/${id}/train/selfcheck`); out(r); } catch (e) { out(e.message); toast(e.message, "err"); }
  });
  $("#ds-train-start").addEventListener("click", async () => {
    out("正在启动训练…");
    try { const r = await api(`/api/datasets/${id}/train/start`, { method: "POST" }); out(r.result); } catch (e) { out(e.message); toast(e.message, "err"); }
  });
  $("#ds-train-status").addEventListener("click", async () => {
    try { const r = await api(`/api/datasets/${id}/train/status`); out(r.job || r); } catch (e) { out(e.message); }
  });
  $("#ds-delete").addEventListener("click", async () => {
    if (!confirm("确认删除整个数据集？此操作会删除图片、标注和训练准备目录。")) return;
    try {
      await api("/api/datasets/" + id, { method: "DELETE" });
      state.selectedDataset = null;
      toast("数据集已删除", "ok"); renderDatasets();
    } catch (e) { toast(e.message, "err"); }
  });
  const viewerItems = imgs.map((im) => ({ url: im.url, prompt: im.caption || "", meta: `${ds.name} · ${im.filename} · ${im.caption_source || "未标注"}`, download: im.filename }));
  box.querySelectorAll("[data-ds-img]").forEach((img, i) => img.addEventListener("click", () => openViewer(viewerItems, i)));
  box.querySelectorAll("[data-img-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("确认删除这张图片及其标注文件？")) return;
    try {
      await api(`/api/datasets/${id}/images/${b.dataset.imgDel}`, { method: "DELETE" });
      toast("图片已删除", "ok"); renderDatasetDetail();
    } catch (e) { toast(e.message, "err"); }
  }));
}

async function renderUsers() {
  const data = await api("/api/users");
  if (state.view !== "users") return;
  const users = data.users || [];
  $("#view").innerHTML = `
    <div class="card"><div class="card-title-row"><h2>工作室成员</h2><span class="badge">${users.length} 人</span></div>
      <table class="table"><thead><tr><th>#</th><th>用户名</th><th>角色</th><th>状态</th><th>创建时间</th><th>操作</th></tr></thead><tbody>
      ${users.map((u) => `<tr><td>${u.id}</td><td>${esc(u.username)}${u.id === state.me.id ? ' <span class="badge">我</span>' : ""}</td>
        <td><select data-user-role="${u.id}" style="width:auto;padding:5px 8px"><option value="admin"${u.role === "admin" ? " selected" : ""}>admin</option><option value="artist"${u.role === "artist" ? " selected" : ""}>artist</option><option value="viewer"${u.role === "viewer" ? " selected" : ""}>viewer</option></select></td>
        <td><span class="badge ${u.active ? "ok" : "err"}">${u.active ? "启用" : "已禁用"}</span></td>
        <td class="muted small">${fmtTime(u.created_at)}</td>
        <td><div class="actions">${u.id === state.me.id ? "" : `<button class="small-btn ${u.active ? "danger" : ""}" data-user-toggle="${u.id}" data-active="${u.active ? "1" : "0"}">${u.active ? "禁用" : "启用"}</button>`}<button class="small-btn" data-user-reset="${u.id}">重置密码</button>${u.id === state.me.id ? "" : `<button class="small-btn danger" data-user-del="${u.id}">删除</button>`}</div></td></tr>`).join("")}
      </tbody></table></div>
    <div class="card"><h3>添加成员</h3>
      <form id="user-form"><div class="form-grid">
        <div><label>用户名</label><input id="u-name" required minlength="2"></div>
        <div><label>密码（至少 6 位）</label><input id="u-pass" type="password" required minlength="6"></div>
        <div><label>角色</label><select id="u-role"><option value="artist">artist（创建任务）</option><option value="viewer">viewer（只读）</option><option value="admin">admin（管理员）</option></select></div>
      </div><div class="form-actions"><button type="submit" class="primary">添加成员</button><span class="muted" id="u-msg"></span></div></form>
    </div>`;
  $("#user-form").addEventListener("submit", async (ev) => {
    ev.preventDefault();
    try { await api("/api/users", { method: "POST", body: { username: $("#u-name").value.trim(), password: $("#u-pass").value, role: $("#u-role").value } }); toast("成员已添加", "ok"); renderUsers(); }
    catch (e) { $("#u-msg").textContent = e.message; toast(e.message, "err"); }
  });
  $$("#view [data-user-role]").forEach((s) => s.addEventListener("change", async () => {
    try { await api("/api/users/" + s.dataset.userRole, { method: "PATCH", body: { role: s.value } }); toast("角色已更新", "ok"); }
    catch (e) { toast(e.message, "err"); renderUsers(); }
  }));
  $$("#view [data-user-toggle]").forEach((b) => b.addEventListener("click", async () => {
    try { await api("/api/users/" + b.dataset.userToggle, { method: "PATCH", body: { active: b.dataset.active !== "1" } }); toast("状态已更新", "ok"); renderUsers(); }
    catch (e) { toast(e.message, "err"); }
  }));
  $$("#view [data-user-reset]").forEach((b) => b.addEventListener("click", async () => {
    const pw = prompt("输入新密码（至少 6 位）");
    if (!pw) return;
    if (pw.length < 6) { toast("密码至少 6 位", "err"); return; }
    try { await api("/api/users/" + b.dataset.userReset, { method: "PATCH", body: { password: pw } }); toast("密码已重置", "ok"); }
    catch (e) { toast(e.message, "err"); }
  }));
  $$("#view [data-user-del]").forEach((b) => b.addEventListener("click", async () => {
    if (!confirm("确认删除这个账号？该用户的登录会话会被清除。")) return;
    try { await api("/api/users/" + b.dataset.userDel, { method: "DELETE" }); toast("账号已删除", "ok"); renderUsers(); }
    catch (e) { toast(e.message, "err"); }
  }));
}

async function renderAudit() {
  const data = await api("/api/audit?limit=200");
  if (state.view !== "audit") return;
  const logs = data.logs || [];
  $("#view").innerHTML = `<div class="card"><div class="card-title-row"><h2>审计日志</h2><span class="badge">最近 ${logs.length} 条</span></div>
    ${logs.length ? `<table class="table"><thead><tr><th>时间</th><th>用户</th><th>动作</th><th>对象</th><th>详情</th></tr></thead><tbody>${logs.map((l) => `<tr><td class="muted small">${fmtTime(l.created_at)}</td><td>${esc(l.username)}</td><td><span class="badge">${esc(l.action)}</span></td><td>${esc(l.target)}</td><td class="muted small">${esc(l.detail)}</td></tr>`).join("")}</tbody></table>` : `<div class="empty">暂无日志</div>`}</div>`;
}

/* auth form handlers */
$("#setup-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  const u = $("#setup-user").value.trim(), p = $("#setup-pass").value, p2 = $("#setup-pass2").value;
  if (p !== p2) { toast("两次密码不一致", "err"); return; }
  try {
    const r = await api("/api/auth/setup", { method: "POST", body: { username: u, password: p } });
    state.me = r.user; toast("管理员已创建", "ok"); showApp();
  } catch (e) { toast(e.message, "err"); }
});
$("#login-form").addEventListener("submit", async (ev) => {
  ev.preventDefault();
  try {
    const r = await api("/api/auth/login", { method: "POST", body: { username: $("#login-user").value.trim(), password: $("#login-pass").value } });
    state.me = r.user; toast("登录成功", "ok"); showApp();
  } catch (e) { toast(e.message, "err"); }
});
$("#lang-toggle").addEventListener("click", toggleLanguage);
$("#lang-toggle-auth").addEventListener("click", toggleLanguage);
$("#logout").addEventListener("click", async () => {
  try { await api("/api/auth/logout", { method: "POST" }); } catch (e) {}
  showAuth(false);
});
$("#change-pass").addEventListener("click", async () => {
  const oldPw = prompt("输入原密码");
  if (!oldPw) return;
  const newPw = prompt("输入新密码（至少 6 位）");
  if (!newPw) return;
  if (newPw.length < 6) { toast("密码至少 6 位", "err"); return; }
  try {
    await api("/api/auth/password", { method: "POST", body: { old_password: oldPw, new_password: newPw } });
    toast("密码已修改，请重新登录", "ok");
    showAuth(false);
  } catch (e) { toast(e.message, "err"); }
});
$("#nav").addEventListener("click", (ev) => {
  const btn = ev.target.closest("button[data-view]");
  if (btn) setView(btn.dataset.view);
});

$("#viewer-close").addEventListener("click", closeViewer);
$("#viewer-backdrop").addEventListener("click", closeViewer);
$("#viewer-prev").addEventListener("click", (ev) => { ev.stopPropagation(); stepViewer(-1); });
$("#viewer-next").addEventListener("click", (ev) => { ev.stopPropagation(); stepViewer(1); });
document.addEventListener("keydown", (ev) => {
  if ($("#image-viewer").classList.contains("hidden")) return;
  if (ev.key === "Escape") closeViewer();
  else if (ev.key === "ArrowLeft") stepViewer(-1);
  else if (ev.key === "ArrowRight") stepViewer(1);
});

boot();
