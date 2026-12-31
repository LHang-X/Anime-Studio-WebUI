# 下载和安装前

## 包里有什么

- Studio 源码、插件源码、安装/启动脚本、文档和测试
- 不包含模型、数据集、图片、历史任务、账号、API Key

模型要自己下载。下载地址和放置目录见 [README.md](README.md) 的「模型下载」。

## install.ps1 会改什么

- 查找本机 ComfyUI。只有传 `-DownloadComfyUI` 且本机找不到时才会下载
- 复制插件到 `ComfyUI/custom_nodes/ComfyUI-DeepSeek-Prompt`，不会动其他插件
- 在 Studio 目录建 `.venv`，安装 `requirements.txt`
- 传 `-InstallVector` 时额外装 Chroma、transformers、torch，并下载 BGE 小模型
- 写 `.studio.json` 记录本机路径

不会上传本地文件，不会删模型、LoRA、数据集和生成图，也不会改 ComfyUI 源码。

## 模型放哪

```text
ComfyUI/models/diffusion_models/anima-base-v1.0.safetensors
ComfyUI/models/text_encoders/qwen_3_06b_base.safetensors
ComfyUI/models/vae/qwen_image_vae.safetensors
ComfyUI/models/loras/anima_wuwa_characters_v1.safetensors
```

LoRA 在仓库的 `loras/` 下，也可以从 README 里的链接直接下载。

## 自检

模型页有「运行环境自检」，会看 ComfyUI、采样器/调度器、底模、LoRA、Anima 三个文件、WD14。数据集页有「训练环境自检」，会看训练器、显卡、底模、图片目录、输出目录、磁盘和 CLIP tokenizer。

## 训练

训练需要本机有 sd-scripts，仓库里不带。没有训练器或没有图片时会直接报错，不会假装在训练。SDXL/Illustrious 在 8GB 显存上会自动降到 512 并开 fp8。
