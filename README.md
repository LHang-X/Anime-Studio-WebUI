# Anime Studio WebUI

一个本地跑的二次元出图工作室控制台，建在 ComfyUI 和 ComfyUI-DeepSeek-Prompt 上。带账号、项目、任务队列、图库、LoRA 数据管理和 AI 提示词/Agent。现在是演示版，数据都在本机，没有部署线上。

## 准备环境

- 已安装 ComfyUI
- ComfyUI 里已安装 `ComfyUI-DeepSeek-Prompt`
- Python 3.10+
- 本机至少一个可用的底模

## 模型下载

仓库里只有代码，大模型需要自己下载后放到 ComfyUI 的 models 目录。

### Anima 一套

| 文件 | 下载 | 放到 |
|---|---|---|
| anima-base-v1.0.safetensors | [Hugging Face](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/diffusion_models/anima-base-v1.0.safetensors) | `ComfyUI/models/diffusion_models/` |
| qwen_3_06b_base.safetensors | [Hugging Face](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/text_encoders/qwen_3_06b_base.safetensors) | `ComfyUI/models/text_encoders/` |
| qwen_image_vae.safetensors | [Hugging Face](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/vae/qwen_image_vae.safetensors) | `ComfyUI/models/vae/` |
| anima_wuwa_characters_v1.safetensors | [下载 LoRA](https://github.com/Liu1187328754/Anime-Studio-WebUI/raw/main/loras/anima_wuwa_characters_v1.safetensors) | `ComfyUI/models/loras/` |

LoRA 用 Git LFS 存的，直接点上面的链接下载就行。如果用命令行 clone，先装好 git-lfs 再执行 `git lfs pull`。

官方文件页：<https://huggingface.co/circlestone-labs/Anima/tree/main/split_files>

放好文件后，可以跑一次 Studio 的「运行环境自检」确认。

## 启动

已有 ComfyUI 时：

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 -CheckOnly `
  -ComfyUI "D:\ComfyUI\ComfyUI-master"

powershell -ExecutionPolicy Bypass -File .\install.ps1 `
  -ComfyUI "D:\ComfyUI\ComfyUI-master"

powershell -ExecutionPolicy Bypass -File .\start.ps1
```

安装器会检测 ComfyUI、补插件、在 Studio 目录创建 `.venv`、装依赖、写 `.studio.json`。不会删你的模型和已有数据。

依赖安装也可以手动来：

```powershell
python -m venv .venv
.\.venv\Scripts\pip install -r requirements.txt
```

启动后打开 <http://127.0.0.1:8200>，第一次会提示创建管理员。没有默认账号。

## 能做什么

- 批量任务队列：一行一条提示词，支持每条多项生成、种子、取消和失败重试
- 出图参数：底模、LoRA、尺寸、步数、CFG、采样器、调度器、高清修复
- 图库和任务详情：点图片放大，支持下载和审核
- 知识库：Chroma + BGE-small-zh 向量检索，和 BM25 混合，缺依赖会回退
- AI 提示词：OpenAI 兼容 API，扩写、批量扩写、提示词教练
- AI 自动化：工作台里的「AI 自动化」标签，可以建任务、查任务、取消/重试、建项目、补知识库
- LoRA 数据：上传图片、自动标注、手动改标注、校验、训练计划、准备训练文件、启动训练
- 本机自检：检查 ComfyUI、采样器/调度器、底模、LoRA、Anima 三件套、WD14
- 中英文切换
- 管理员可以建 API Token，给脚本调用

## 采样器和模型

采样器/调度器不是写死的，启动时从当前 ComfyUI 的 `KSampler` 读选项。本机没有的选项会在创建任务时退回可用值。

底模和 LoRA 可以从 ComfyUI 扫描列表里选，也可以点「从电脑选择…」直接挑文件导入到 ComfyUI 的 models 目录。

## 训练

LoRA 数据页可以：

- 用 WD14 本地模型或视觉 API 自动标注，也可以手动改
- 生成训练计划、准备训练文件
- 启动训练并查看日志和输出

训练依赖本机的 `sd-scripts`（`sdxl_train_network.py`、`anima_train_network.py`），不随仓库分发。8GB 显存下 SDXL/Illustrious 会自动降到 512 分辨率并开 fp8。SDXL 训练我已经实际跑通过；Anima 训练目前只验证了准备和自检，还没完整跑完。

训练环境和训练图片目录的位置可以在「训练环境自检」里看到。

## 说明

- 演示用，不是生产系统。没有线上部署、多租户、计费等能力。
- 数据都在 `data/`，默认不进 git。
- 更多版本记录看 [CHANGELOG.md](CHANGELOG.md)，安装前的注意项看 [BEFORE_DOWNLOAD.md](BEFORE_DOWNLOAD.md)。
