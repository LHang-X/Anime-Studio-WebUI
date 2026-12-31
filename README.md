# Anime Studio WebUI

Anime Studio WebUI 是一个本地二次元出图工作室控制台。后端 FastAPI + SQLite，前端原生 JS，出图接 ComfyUI 的 `AutoImageGenerator`。目前是演示版，数据都存在本机，第一次打开会让你创建管理员。

它把出图相关的东西放在一个界面里：账号、项目、批量任务、图库、LoRA 数据，加上提示词扩写、知识库检索和 AI 自动化。我想做的是让不会写提示词、不会编 ComfyUI 工作流的人，也能在浏览器里完成从想法到出图的流程。

## 功能

**工作台**  
手动模式下可以贴多条提示词，一行一条，设置底模、LoRA、尺寸、步数、CFG、采样器、调度器、高清修复和种子。每条提示词可以生成多次，任务按队列串行跑，失败项可以单独重试。底模、LoRA、采样器和调度器都从本机 ComfyUI 实时读取；本机没有的选项会回退到可用值。

**AI 自动化**  
工作台里还有一个「AI 自动化」标签。输入目标后，Agent 通过 JSON 工具循环调用检索、查看项目、扩写提示词、创建任务、查任务状态、取消或重试任务、新建项目、补充知识库等工具，过程会留下 trace。默认允许直接操作，也可以关掉执行权限，只生成任务草稿。

**知识库与提示词**  
知识库支持上传 Markdown/TXT 文档和检索。向量部分用 Chroma + BGE-small-zh，和 BM25 做混合检索；缺依赖或模型时会回退到 BM25 + 哈希向量。AI 设置里可以配置任意 OpenAI 兼容接口，用于提示词扩写、批量扩写和提示词教练。

**LoRA 数据**  
可以按角色、画风、物品建立数据集，上传图片后用 WD14 或视觉 API 自动标注，也能手动修改。支持校验数据、生成训练计划、准备训练文件、启动训练和查看日志。训练环境、采样器、底模、LoRA、Anima 三件套和 WD14 都有自检入口。

**角色库**  
可以直接分析本机 LoRA：读 safetensors 元数据、标签频率和插件里的角色表，自动生成角色卡。也可以按数据集里的标注提取高频标签生成角色草稿。角色卡支持新增、编辑、删除，能设置提示词、负向词、LoRA 和强度，还能给角色加图片。拖一个 LoRA 文件进页面就能开始分析，也可以跳到模型页或打开 LoRA 文件夹。

**其他**  
图库和任务详情可以放大看图和下载，支持审核与 ZIP 导出；界面支持中英文切换；管理员可以创建 API Token 供脚本调用。

## 技术实现

- 任务队列用 SQLite 保存，单 worker 串行提交 ComfyUI，支持取消、失败重试和状态查询
- 提示词链用 LangChain（`ChatPromptTemplate | ChatOpenAI | StrOutputParser`），模型返回不稳定 JSON 时有解析兜底
- 知识库文档按 420 字切块、60 字重叠；分词混合英文标签和中文二元组，按 BM25 与向量分数融合后取 Top K
- Agent 是受限的 JSON ReAct 循环，最多 6 步，工具参数由 Python 侧校验后再执行
- 训练通过本机 `sd-scripts` 的 SDXL/Anima 训练脚本，自动生成配置、数据集目录和启动命令

## 运行

需要先装好 ComfyUI 和 Python 3.10+，模型放到 ComfyUI 的 models 目录。

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 `
  -ComfyUI "D:\ComfyUI\ComfyUI-master"

powershell -ExecutionPolicy Bypass -File .\start.ps1
```

启动后打开 <http://127.0.0.1:8200>。安装和依赖的细节看 [BEFORE_DOWNLOAD.md](BEFORE_DOWNLOAD.md)。

## 模型

仓库不放模型，模型从官方仓库下载：

| 文件 | 下载 |
|---|---|
| anima-base-v1.0.safetensors | [Hugging Face](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/diffusion_models/anima-base-v1.0.safetensors) |
| qwen_3_06b_base.safetensors | [Hugging Face](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/text_encoders/qwen_3_06b_base.safetensors) |
| qwen_image_vae.safetensors | [Hugging Face](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/vae/qwen_image_vae.safetensors) |
| anima_wuwa_characters_v1.safetensors | [GitHub](https://github.com/LHang-X/Anime-Studio-WebUI/raw/main/loras/anima_wuwa_characters_v1.safetensors) |

官方模型页：<https://huggingface.co/circlestone-labs/Anima/tree/main/split_files>。LoRA 用 Git LFS 存储，命令行 clone 后需要 `git lfs pull`。

## 目录

```text
app/        FastAPI 后端：认证、项目、任务、RAG、AI、Agent、数据库
web/        原生 JS 前端
scripts/    备份恢复和自动化示例
tests/      单元测试
vendor/     ComfyUI-DeepSeek-Prompt 插件源码
```

## 测试

```powershell
python -m unittest discover -s tests
```

目前 14 个测试，覆盖任务创建、种子、模型家族、RAG、Agent 解析、权限和 API Token。
