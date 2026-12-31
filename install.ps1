param(
  [string]$ComfyUI = $env:COMFYUI_ROOT,
  [string]$PluginDir = $env:STUDIO_PLUGIN_DIR,
  [string]$Python = $env:STUDIO_PYTHON,
  [switch]$DownloadComfyUI,
  [switch]$UpdatePlugin,
  [switch]$InstallVector,
  [switch]$SkipDeps,
  [switch]$CheckOnly,
  [switch]$AcceptModelOverwrite,
  [switch]$SkipModels
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$configPath = Join-Path $root ".studio.json"

function Test-ComfyRoot([string]$p) {
  if (-not $p) { return $false }
  return (Test-Path -LiteralPath (Join-Path $p "main.py")) -and (Test-Path -LiteralPath (Join-Path $p "custom_nodes"))
}

function Find-ComfyUI {
  $candidates = @()
  if ($ComfyUI) { $candidates += $ComfyUI }
  if ($env:COMFYUI_ROOT) { $candidates += $env:COMFYUI_ROOT }
  $candidates += @(
    "D:\ComfyUI\ComfyUI-master", "D:\ComfyUI", "C:\ComfyUI",
    (Join-Path $root "ComfyUI"), (Join-Path $root "vendor\ComfyUI"),
    (Join-Path $root "runtime\ComfyUI"), (Join-Path $root "ComfyUI_windows_portable\ComfyUI"),
    (Join-Path $env:USERPROFILE "ComfyUI"), (Join-Path $env:USERPROFILE "Documents\ComfyUI"),
    (Join-Path $env:LOCALAPPDATA "Programs\ComfyUI")
  )
  foreach ($c in $candidates) {
    if ($c -and (Test-ComfyRoot $c)) { return (Resolve-Path -LiteralPath $c).Path }
  }
  return $null
}

function Find-Python {
  $candidates = @()
  if ($Python) { $candidates += $Python }
  $candidates += @(
    (Join-Path $root ".venv\Scripts\python.exe"),
    (Join-Path $root "venv\Scripts\python.exe")
  )
  if ($script:ComfyRoot) {
    $parent = Split-Path -Parent $script:ComfyRoot
    $candidates += @(
      (Join-Path $parent "venv\Scripts\python.exe"),
      (Join-Path $parent "python_embeded\python.exe"),
      (Join-Path $parent "python_embed\python.exe")
    )
  }
  $candidates += "python"
  foreach ($c in $candidates) {
    if (-not $c) { continue }
    try {
      if ($c -eq "python" -or (Test-Path -LiteralPath $c)) {
        $ver = & $c -c "import sys; print(sys.version_info[0], sys.version_info[1])" 2>$null
        if ($LASTEXITCODE -eq 0 -and $ver) {
          $parts = "$ver".Trim().Split(" ")
          if ([int]$parts[0] -ge 3 -and [int]$parts[1] -ge 10) {
            if ($c -eq "python") { return (Get-Command python).Source } else { return $c }
          }
        }
      }
    } catch {}
  }
  return $null
}

Write-Host "Anime Studio WebUI - 安装/集成检查"
$script:ComfyRoot = Find-ComfyUI

if (-not $script:ComfyRoot) {
  if ($DownloadComfyUI) {
    $installRoot = Join-Path $root "runtime"
    New-Item -ItemType Directory -Force -Path $installRoot | Out-Null
    Write-Host "未找到 ComfyUI，正在从 ComfyUI GitHub 官方 Releases 下载 Windows Portable..."
    $api = "https://api.github.com/repos/comfyanonymous/ComfyUI/releases/latest"
    $release = Invoke-RestMethod -Uri $api -Headers @{ "User-Agent" = "Anime-Studio-Installer" } -TimeoutSec 60
    $asset = $release.assets | Where-Object { $_.name -match "ComfyUI_windows_portable.*\.7z$" } | Select-Object -First 1
    if (-not $asset) { throw "未在最新 Release 找到 ComfyUI_windows_portable*.7z，请手动下载 ComfyUI 并传 -ComfyUI 路径" }
    $archive = Join-Path $installRoot $asset.name
    if (-not (Test-Path -LiteralPath $archive)) {
      Write-Host "下载 $($asset.name) ($([math]::Round($asset.size / 1MB, 1)) MB)..."
      Invoke-WebRequest -Uri $asset.browser_download_url -OutFile $archive -UseBasicParsing
    }
    $sevenZip = (Get-Command 7z -ErrorAction SilentlyContinue).Source
    if (-not $sevenZip) {
      $candidate = @("C:\Program Files\7-Zip\7z.exe", "C:\Program Files (x86)\7-Zip\7z.exe") | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
      if ($candidate) { $sevenZip = $candidate }
    }
    if (-not $sevenZip) { throw "已下载 $archive，但未找到 7-Zip；请安装 7-Zip 后手动解压到 runtime，再重新运行安装" }
    Write-Host "解压到 $installRoot ..."
    & $sevenZip x $archive "-o$installRoot" -y | Out-Null
    $portable = Get-ChildItem -Path $installRoot -Directory -Filter "ComfyUI_windows_portable" | Select-Object -First 1
    $candidateRoot = if ($portable) { Join-Path $portable.FullName "ComfyUI" } else { Join-Path $installRoot "ComfyUI" }
    if (Test-ComfyRoot $candidateRoot) { $script:ComfyRoot = (Resolve-Path -LiteralPath $candidateRoot).Path }
    else { throw "解压完成但未找到 ComfyUI 目录：$candidateRoot" }
  } else {
    Write-Host "未找到 ComfyUI。" -ForegroundColor Yellow
    Write-Host "请指定已有目录： .\install.ps1 -ComfyUI `"D:\ComfyUI\ComfyUI-master`""
    Write-Host "或自动下载官方 portable： .\install.ps1 -DownloadComfyUI"
    if ($CheckOnly) { exit 2 } else { throw "缺少 ComfyUI；不会覆盖已有安装。请提供路径或使用 -DownloadComfyUI" }
  }
}
Write-Host "ComfyUI: $script:ComfyRoot" -ForegroundColor Green

# Plugin: use existing install; copy from sibling/source only when missing
$pluginCandidates = @()
if ($PluginDir) { $pluginCandidates += $PluginDir }
if ($env:STUDIO_PLUGIN_DIR) { $pluginCandidates += $env:STUDIO_PLUGIN_DIR }
$pluginCandidates += @(
  (Join-Path $root "vendor\ComfyUI-DeepSeek-Prompt"),
  (Join-Path (Split-Path -Parent $root) "ComfyUI-DeepSeek-Prompt"),
  (Join-Path $script:ComfyRoot "custom_nodes\ComfyUI-DeepSeek-Prompt")
)
$sourcePlugin = $null
foreach ($p in $pluginCandidates) {
  if ($p -and (Test-Path -LiteralPath (Join-Path $p "characters.json"))) { $sourcePlugin = (Resolve-Path -LiteralPath $p).Path; break }
}
$installedPlugin = Join-Path $script:ComfyRoot "custom_nodes\ComfyUI-DeepSeek-Prompt"
if ($sourcePlugin -and ($sourcePlugin -ne $installedPlugin) -and -not (Test-Path -LiteralPath (Join-Path $installedPlugin "characters.json"))) {
  if ($CheckOnly) { Write-Host "将安装插件到：$installedPlugin" }
  else {
    New-Item -ItemType Directory -Force -Path $installedPlugin | Out-Null
    Copy-Item -Path (Join-Path $sourcePlugin "*") -Destination $installedPlugin -Recurse -Force
    Write-Host "已安装插件：$installedPlugin" -ForegroundColor Green
  }
} elseif ($sourcePlugin -and $UpdatePlugin -and ($sourcePlugin -ne $installedPlugin)) {
  if (-not $CheckOnly) {
    Copy-Item -Path (Join-Path $sourcePlugin "*") -Destination $installedPlugin -Recurse -Force
    Write-Host "已更新插件：$installedPlugin" -ForegroundColor Green
  }
} elseif (Test-Path -LiteralPath (Join-Path $installedPlugin "characters.json")) {
  Write-Host "已存在插件：$installedPlugin" -ForegroundColor Green
} else {
  Write-Host "未找到 ComfyUI-DeepSeek-Prompt 插件；生成功能会不可用（不会覆盖 custom_nodes 里的其他内容）" -ForegroundColor Yellow
}

# Bundled model assets (optional). Same-name files are overwritten after explicit notice.
$bundleModels = Join-Path $root "bundle\models"
if (Test-Path -LiteralPath $bundleModels) {
  $modelFiles = @(Get-ChildItem -LiteralPath $bundleModels -Recurse -File -ErrorAction SilentlyContinue | Where-Object { $_.Name -notlike ".*" -and $_.Extension -in ".safetensors", ".ckpt", ".pt", ".pth", ".bin" })
  if ($modelFiles.Count -gt 0) {
    $totalGB = [math]::Round((($modelFiles | Measure-Object -Property Length -Sum).Sum / 1GB), 2)
    Write-Host ""
    Write-Host "==== 安装包内含模型资产（下载前须知） ====" -ForegroundColor Yellow
    Write-Host "共 $($modelFiles.Count) 个文件，约 $totalGB GB："
    foreach ($f in $modelFiles) {
      $rel = $f.FullName.Substring($bundleModels.Length).TrimStart("\\")
      $dest = Join-Path (Join-Path $script:ComfyRoot "models") $rel
      $state = if (Test-Path -LiteralPath $dest) { "已存在 -> 将覆盖" } else { "新增" }
      Write-Host "  $rel  [$state]"
    }
    Write-Host "目标目录：$script:ComfyRoot\models"
    Write-Host "行为：复制到 ComfyUI 的 models 对应子目录；同名文件会被覆盖；不会删除其他模型、LoRA、数据集或图片。"
    Write-Host "不会上传任何本地文件；不会修改 ComfyUI 源码；仅在 -DownloadComfyUI 且本机没有 ComfyUI 时才下载 ComfyUI。"
    if ($CheckOnly) {
      Write-Host "CheckOnly：未复制任何模型。"
    } elseif ($SkipModels) {
      Write-Host "已按 -SkipModels 跳过模型复制。" -ForegroundColor Yellow
    } else {
      $confirmed = $AcceptModelOverwrite
      if (-not $confirmed) {
        $answer = Read-Host "输入 YES 同意复制并覆盖同名模型文件；其他输入将跳过模型复制"
        $confirmed = ($answer -eq "YES")
      }
      if (-not $confirmed) {
        Write-Host "未确认，跳过模型复制；Studio 仍可使用本机已有模型。" -ForegroundColor Yellow
      } else {
        foreach ($f in $modelFiles) {
          $rel = $f.FullName.Substring($bundleModels.Length).TrimStart("\\")
          $dest = Join-Path (Join-Path $script:ComfyRoot "models") $rel
          New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dest) | Out-Null
          Copy-Item -LiteralPath $f.FullName -Destination $dest -Force
          Write-Host "已复制/覆盖：$dest" -ForegroundColor Green
        }
      }
    }
  }
}

# Python / venv
$basePython = Find-Python
if (-not $basePython) { throw "未找到 Python 3.10+；请安装 Python 或传 -Python 路径" }
$venvPython = Join-Path $root ".venv\Scripts\python.exe"
if ($Python -and (Test-Path -LiteralPath $Python)) { $venvPython = $Python }
if (-not (Test-Path -LiteralPath $venvPython)) {
  if ($CheckOnly) { Write-Host "将创建 .venv 并安装 requirements.txt（当前 Python：$basePython）" }
  elseif ($SkipDeps) { $venvPython = $basePython }
  else {
    Write-Host "创建 Studio 独立虚拟环境 .venv（不改 ComfyUI 的 venv）..."
    & $basePython -m venv (Join-Path $root ".venv")
    $venvPython = Join-Path $root ".venv\Scripts\python.exe"
  }
}
if (-not $SkipDeps -and -not $CheckOnly) {
  Write-Host "安装 Studio 依赖（含 LangChain）..."
  & $venvPython -m pip install --disable-pip-version-check -r (Join-Path $root "requirements.txt")
  if ($LASTEXITCODE -ne 0) { throw "依赖安装失败" }
  if ($InstallVector) {
    Write-Host "安装本地语义向量依赖（Chroma + transformers + torch，下载体积较大）..."
    & $venvPython -m pip install --disable-pip-version-check -r (Join-Path $root "requirements-vector.txt")
    if ($LASTEXITCODE -ne 0) { throw "向量依赖安装失败" }
    & $venvPython (Join-Path $root "scripts\download_embedding.py")
  }
}
if ($CheckOnly) {
  Write-Host "Python: $venvPython"
  $models = Join-Path $script:ComfyRoot "models\checkpoints"
  $count = if (Test-Path -LiteralPath $models) { (Get-ChildItem $models -File -ErrorAction SilentlyContinue).Count } else { 0 }
  Write-Host "ComfyUI 底模数量：$count（安装包如含 bundle/models，会在确认后复制；否则请自行放入 $models）"
  if (-not $InstallVector) { Write-Host "语义向量检索需额外安装：install.ps1 -InstallVector（Chroma + BGE-small-zh-v1.5）" }
  Write-Host "检查完成（CheckOnly，未写入任何配置）"
  exit 0
}

$cfg = @{
  comfyui_root = $script:ComfyRoot
  comfyui_url = "http://127.0.0.1:8188"
  plugin_dir = if ($sourcePlugin) { $sourcePlugin } else { $installedPlugin }
  python = $venvPython
  installed_at = (Get-Date).ToString("o")
}
$cfg | ConvertTo-Json -Depth 4 | Set-Content -LiteralPath $configPath -Encoding UTF8
Write-Host "写入配置：$configPath" -ForegroundColor Green
Write-Host "启动 Studio：powershell -ExecutionPolicy Bypass -File .\start.ps1" -ForegroundColor Green
