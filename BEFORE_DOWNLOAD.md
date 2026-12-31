# 下载前须知 / Before You Download

这份说明写在最前面。下载安装包、运行 `install.ps1` 或 `start.ps1` 之前，请先看完。

## 1. 安装包会携带什么

- Studio 源码、ComfyUI 插件源码、安装/启动脚本、文档、测试
- 可选：一套模型资产（仅一套，不包含作者机器上的全部模型）
  - 当前本机生成链路的一套 Anima 资产：
    - `models/diffusion_models/anima-base-v1.0.safetensors`（约 3.90 GiB）
    - `models/text_encoders/qwen_3_06b_base.safetensors`（约 1.11 GiB）
    - `models/vae/qwen_image_vae.safetensors`（约 0.24 GiB）
    - `models/loras/anima_wuwa_characters_v1.safetensors`（约 0.17 GiB）
  - 合计约 **5.41 GiB**（实际以发布包内 `bundle/manifest.json` 为准）
- 安装包**不包含**：API Key、账号密码、历史任务、生成图片、数据集图片、个人 `data/` 数据库、`.deps/`、测试输出、其他模型/LoRA

## 1.1 Demo 模型分卷

模型资产不放进 git 仓库，而是作为 GitHub Release 附件分卷发布：

```text
Anime-Studio-WebUI-v1.5.2-demo-models.7z.001
Anime-Studio-WebUI-v1.5.2-demo-models.7z.002
...
```

下载全部分卷后，用 7-Zip 从 `.001` 解压到 Studio 根目录，得到 `bundle/models/` 与 `bundle/manifest.json`，再运行 `install.ps1`。

每个分卷小于 GitHub Release 单文件上限，模型不进入 git 历史。

## 2. install.ps1 会做什么

1. 查找本机已有的 ComfyUI 目录；只有指定 `-DownloadComfyUI` 且未找到时才下载 ComfyUI 官方 portable
2. 复制/更新插件到 `ComfyUI/custom_nodes/ComfyUI-DeepSeek-Prompt`（不删除 custom_nodes 里的其他插件）
3. **如果发布包内存在 `bundle/models/`**：
   - 先把将要复制的文件和目标位置打印出来
   - 对已存在的同名文件，显示「已存在 -> 将覆盖」
   - 需要手动输入 `YES` 或传 `-AcceptModelOverwrite` 才会复制；传 `-SkipModels` 跳过
   - 复制到 `ComfyUI/models/` 对应子目录，**同名文件会被覆盖**
   - 不会删除其他模型、LoRA、数据集或生成的图片
4. 创建 Studio 独立虚拟环境 `.venv` 并安装 `requirements.txt`
5. 可选 `-InstallVector`：安装 Chroma/transformers/torch 并下载 BGE 小模型（体积较大）
6. 写入 `.studio.json`（ComfyUI 路径、Python 路径等本机配置）
7. `start.ps1` 会读取 `.studio.json`，必要时启动 ComfyUI，再启动 Studio

## 3. 不会做什么

- 不会上传本机文件、生成图片、LoRA、数据到任何外部服务
- 不会删除其他模型、LoRA、数据集或输出
- 不会把 API Key 写进源码或发布包
- 不会默认下载或覆盖 ComfyUI 源码；只有主动传 `-DownloadComfyUI` 才下载

## 4. 覆盖同名模型前请自己备份

发布包中的模型与本地已有模型**文件名相同会覆盖**。如果你本机已有同名文件且不想被替换，请先备份，或传：

```powershell
.\install.ps1 -SkipModels
```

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

以发布包内 `bundle/manifest.json`、`README.md`、`CHANGELOG.md` 为准。
