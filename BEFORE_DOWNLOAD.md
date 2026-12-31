# 下载前须知 / Before You Download

这份说明写在最前面。下载安装包、运行 `install.ps1` 或 `start.ps1` 之前，请先看完。

## 1. 仓库 / 安装包会携带什么

- Studio 源码、ComfyUI 插件源码、安装/启动脚本、文档、测试
- 安装包**不包含任何模型权重、LoRA、数据集、图片、历史数据库、API Key 或账号密码**

模型需要用户自己从官方来源下载，并按 README 的表格放到本机 ComfyUI：

```text
ComfyUI/models/diffusion_models/anima-base-v1.0.safetensors
ComfyUI/models/text_encoders/qwen_3_06b_base.safetensors
ComfyUI/models/vae/qwen_image_vae.safetensors
ComfyUI/models/loras/<你自己的 LoRA>.safetensors
```

官方下载链接见 [README.md](README.md) 的「模型下载与放置」。作者的 `anima_wuwa_characters_v1.safetensors` 是本地自用 LoRA，没有公开链接，不在仓库内。

## 2. install.ps1 会做什么

1. 查找本机已有的 ComfyUI 目录；只有指定 `-DownloadComfyUI` 且未找到时才下载 ComfyUI 官方 portable
2. 复制/更新插件到 `ComfyUI/custom_nodes/ComfyUI-DeepSeek-Prompt`（不删除 custom_nodes 里的其他插件）
3. 创建 Studio 独立虚拟环境 `.venv` 并安装 `requirements.txt`
4. 可选 `-InstallVector`：安装 Chroma/transformers/torch 并下载 BGE 小模型（体积较大）
5. 写入 `.studio.json`（ComfyUI 路径、Python 路径等本机配置）
6. `start.ps1` 会读取 `.studio.json`，必要时启动 ComfyUI，再启动 Studio

> 安装器保留了一个可选的 `bundle/models/` 处理分支，只在你手动把文件放进 `bundle/models/` 时才会触发；本仓库和发布包默认不含这个目录。

## 3. 不会做什么

- 不会上传本机文件、生成图片、LoRA、数据到任何外部服务
- 不会删除其他模型、LoRA、数据集或输出
- 不会把 API Key 写进源码或发布包
- 不会默认下载或覆盖 ComfyUI 源码；只有主动传 `-DownloadComfyUI` 才下载

## 4. 模型文件由用户自己管理

- 仓库/安装包不会覆盖你的模型或 LoRA
- 如果你手工使用可选的 `bundle/models/`，安装器会先列出文件并要求确认，同名文件才会覆盖
- 常规使用：自己下载官方 Anima 文件，放到 `ComfyUI/models/...`，不要放进 Studio 仓库

## 5. 生成/训练本机自检

Studio 页面「模型」→「运行环境自检」，以及数据集页面「训练环境自检」，会检查：

- ComfyUI 是否连接
- 本机采样器 / 调度器列表（不是固定写死的选项；缺省回退并显示）
- 本机 checkpoint / LoRA
- Anima 需要的 UNET / Qwen CLIP / Qwen VAE 是否齐全
- WD14 标注模型是否存在（没有时可用视觉 API 或模板兜底）
- LoRA 训练：sd-scripts 训练器脚本、显卡显存、训练图片数量、输出目录、磁盘空间

采样器和调度器下拉框从本机 ComfyUI 的 `KSampler` 选项读取；如果某个选项在本机不存在，提交任务时会回退到本机可用的采样器/调度器，不会按作者机器的固定参数硬跑。

## 6. LoRA 训练与 AI 辅助标注

- 数据来自你上传到 Studio 的数据集（不随发布包分发）
- 标注来源：
  - WD14 本地模型（存在 `models/wd14/model-v3.onnx` 时）
  - OpenAI 兼容视觉 API（本机设置 `VISION_API_KEY` 等环境变量时）
  - 模板兜底（前两者不可用时）
- 真正训练需要本机安装 `sd-scripts`（含 `sdxl_train_network.py` / `anima_train_network.py` 等）和对应底模；发布包不包含训练器、训练数据或训练好的 LoRA
- 没有训练器时页面会明确报错；不会假装训练成功
- 8GB 显存下 SDXL/Illustrious 训练会自动降到 512 分辨率并启用 `fp8_base`；Anima 训练使用 sd-scripts 的 `anima_train_network.py`，仍需本机 Anima 三件套与足够显存
- 当前验证范围：SDXL/Illustrious 真实训练已跑通一步/21 步冒烟（生成 LoRA 文件）；Anima 训练只做了准备与自检，尚未完整跑完

## 7. 版本与模型清单

模型下载链接与放置目录以 `README.md`、`CHANGELOG.md` 为准；本仓库不含权重文件。
