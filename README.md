# Anime Studio WebUI

这是一个本地二次元出图工作室控制台，FastAPI + SQLite 做后端，原生 JS 做前端，出图接 ComfyUI，目前是 demo，数据都在本机，第一次打开会让你创建管理员。

功能围绕出图流程来做：账号、项目、批量任务、图库和 LoRA 数据管理；也接了 LangChain 做提示词扩写，知识库用 Chroma + BGE-small-zh 和 BM25 混合检索，外加一个工具调用循环，可以查项目、建任务、取消或重试任务、补知识库。

## 模型

仓库不放模型，自己下载后放到 ComfyUI 的 models 目录：

| 文件 | 下载 | 放到 |
|---|---|---|
| anima-base-v1.0.safetensors | [Hugging Face](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/diffusion_models/anima-base-v1.0.safetensors) | `ComfyUI/models/diffusion_models/` |
| qwen_3_06b_base.safetensors | [Hugging Face](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/text_encoders/qwen_3_06b_base.safetensors) | `ComfyUI/models/text_encoders/` |
| qwen_image_vae.safetensors | [Hugging Face](https://huggingface.co/circlestone-labs/Anima/resolve/main/split_files/vae/qwen_image_vae.safetensors) | `ComfyUI/models/vae/` |
| anima_wuwa_characters_v1.safetensors | [GitHub](https://github.com/LHang-X/Anime-Studio-WebUI/raw/main/loras/anima_wuwa_characters_v1.safetensors) | `ComfyUI/models/loras/` |

LoRA 放在仓库的 `loras/` 里，用 Git LFS 存储；网页上点链接就能下载，命令行 clone 的话先装 git-lfs，再执行 `git lfs pull`。

## 启动

需要先装 ComfyUI 和 Python 3.10+。

```powershell
powershell -ExecutionPolicy Bypass -File .\install.ps1 `
  -ComfyUI "D:\ComfyUI\ComfyUI-master"

powershell -ExecutionPolicy Bypass -File .\start.ps1
```

安装脚本会补插件、创建 `.venv`、装依赖、写 `.studio.json`，不会动已有的模型和数据。

启动后打开 <http://127.0.0.1:8200>，第一次进入会提示创建管理员。

## 配置

- AI API：登录后进「AI 设置」，填 Base URL、Key 和模型
- ComfyUI 路径：安装时传 `-ComfyUI`，或者改根目录的 `.studio.json`
- 模型和 LoRA：放 ComfyUI 的 `models` 目录；页面里也能点「重新扫描」或「从电脑选择」
- 数据：`data/`，数据库是 `data/studio.db`

## 训练

LoRA 数据页可以打标签、校验数据、生成训练计划、准备训练文件、启动训练；训练用本机的 `sd-scripts`，启动前先跑一次「训练环境自检」，看显卡和路径对不对。

## 其他

单测：

```powershell
python -m unittest discover -s tests
```

插件源码在 `vendor/ComfyUI-DeepSeek-Prompt`，更多说明在 [BEFORE_DOWNLOAD.md](BEFORE_DOWNLOAD.md) 和 [CHANGELOG.md](CHANGELOG.md)。
