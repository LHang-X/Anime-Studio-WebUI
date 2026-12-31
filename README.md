# Anime Studio WebUI

一个本地运行的二次元出图工作室控制台，建在 ComfyUI 和 ComfyUI-DeepSeek-Prompt 上。

这是演示版：账号、项目、任务队列、图库、LoRA 数据管理，还有提示词扩写、知识库检索和 AI 自动化。所有数据保存在本机，首次打开会自动建库。

## 模型

仓库只放代码，模型需要自己下载。下载后放到 ComfyUI 对应目录：

| 文件 | 下载 | 放到 |
|---|---|---|
| anima-base-v1.0.safetensors | [Hugging Face](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/diffusion_models/anima-base-v1.0.safetensors) | `ComfyUI/models/diffusion_models/` |
| qwen_3_06b_base.safetensors | [Hugging Face](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/text_encoders/qwen_3_06b_base.safetensors) | `ComfyUI/models/text_encoders/` |
| qwen_image_vae.safetensors | [Hugging Face](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/vae/qwen_image_vae.safetensors) | `ComfyUI/models/vae/` |
| anima_wuwa_characters_v1.safetensors | [GitHub](https://github.com/LHang-X/Anime-Studio-WebUI/raw/main/loras/anima_wuwa_characters_v1.safetensors) | `ComfyUI/models/loras/` |

LoRA 用 Git LFS 存放。网页点链接直接下载；命令行 clone 的话先装 git-lfs，再执行 `git lfs pull`。

官方模型页：<https://huggingface.co/circlestone-labs/Anima/tree/main/split_files>

## 启动

需要先装好 ComfyUI，并有 Python 3.10+。

```powershell
# 已有 ComfyUI
powershell -ExecutionPolicy Bypass -File .\install.ps1 `
  -ComfyUI "D:\ComfyUI\ComfyUI-master"

powershell -ExecutionPolicy Bypass -File .\start.ps1
```

安装器会补插件、建 `.venv`、装依赖、写 `.studio.json`。不会删已有模型和数据。

启动后打开 <http://127.0.0.1:8200>，第一次进入会提示创建管理员。

## 功能

- 批量出图：一行一条提示词，支持多条生成、种子、取消和重试
- 图库与任务：查看任务进度、图片放大、下载、审核、导出 ZIP
- AI 提示词：配置 OpenAI 兼容 API 后扩写、批量扩写、对话教练
- AI 自动化：在「手动创作 / AI 自动化」之间切换，Agent 可以建任务、查状态、取消/重试、建项目、补知识库
- 知识库：Chroma + BGE-small-zh + BM25 混合检索，缺少依赖时自动回退
- LoRA 数据：上传图片、WD14/视觉 API 自动标注、手动改标注、训练计划、准备训练文件、启动训练
- 本机自检：检查采样器/调度器、底模、LoRA、Anima 三件套、WD14 和训练环境
- 中英文切换

## 改哪里

- AI API：登录后进入「AI 设置」填 Base URL、Key 和模型
- ComfyUI 路径：安装时传 `-ComfyUI`，或改项目根目录的 `.studio.json`
- 模型：放在 `ComfyUI/models/...`，页面点「重新扫描」或「从电脑选择」
- LoRA：放在 `ComfyUI/models/loras/`，工作台选 LoRA
- 数据：`data/`，数据库是 `data/studio.db`

## 训练

LoRA 数据页可以自动标注、校验、生成训练计划、准备训练文件、启动训练和看日志。训练依赖本机安装的 `sd-scripts`，启动前点「训练环境自检」确认路径和显卡。

## 测试

```powershell
python -m unittest discover -s tests
```
