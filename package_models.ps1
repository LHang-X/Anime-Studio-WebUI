param(
  [string]$ComfyUI = $env:COMFYUI_ROOT,
  [string]$Version = "1.5.2",
  [switch]$NoArchive,
  [int]$VolumeMB = 1900
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $ComfyUI) { $ComfyUI = "D:\ComfyUI\ComfyUI-master" }
if (-not (Test-Path -LiteralPath (Join-Path $ComfyUI "models"))) { throw "ComfyUI/models 不存在：$ComfyUI" }

# One coherent demo set for the bundled Anima LoRA. WAI and other LoRAs are intentionally excluded.
$assets = @(
  @{ Rel = "diffusion_models\anima-base-v1.0.safetensors"; Src = "diffusion_models\anima-base-v1.0.safetensors" },
  @{ Rel = "text_encoders\qwen_3_06b_base.safetensors"; Src = "text_encoders\qwen_3_06b_base.safetensors" },
  @{ Rel = "vae\qwen_image_vae.safetensors"; Src = "vae\qwen_image_vae.safetensors" },
  @{ Rel = "loras\anima_wuwa_characters_v1.safetensors"; Src = "loras\anima_wuwa_characters_v1.safetensors" }
)

$bundle = Join-Path $root "bundle"
$bundleModels = Join-Path $bundle "models"
New-Item -ItemType Directory -Force -Path $bundleModels | Out-Null

$manifestFiles = @()
$total = [int64]0
foreach ($a in $assets) {
  $src = Join-Path (Join-Path $ComfyUI "models") $a.Src
  if (-not (Test-Path -LiteralPath $src)) { throw "缺少模型文件：$src" }
  $dst = Join-Path $bundleModels $a.Rel
  New-Item -ItemType Directory -Force -Path (Split-Path -Parent $dst) | Out-Null
  Copy-Item -LiteralPath $src -Destination $dst -Force
  $len = (Get-Item -LiteralPath $dst).Length
  $total += $len
  $hash = (Get-FileHash -LiteralPath $dst -Algorithm SHA256).Hash.ToLower()
  $manifestFiles += [ordered]@{
    path = "bundle/models/" + ($a.Rel -replace "\\", "/")
    target = "models/" + ($a.Rel -replace "\\", "/")
    bytes = $len
    sha256 = $hash
  }
  Write-Host ("已复制 {0} ({1:N2} GB)" -f $a.Rel, ($len / 1GB)) -ForegroundColor Green
}

$manifest = [ordered]@{
  name = "Anime-Studio-WebUI Demo Model Set"
  version = $Version
  set = "Anima (UNET + Qwen3 CLIP + Qwen VAE + anima_wuwa_characters_v1 LoRA)"
  file_count = $manifestFiles.Count
  total_bytes = $total
  total_gib = [math]::Round($total / 1GB, 3)
  files = $manifestFiles
  notes = "Extract all 7z volumes to the Studio root so bundle/models exists, then run install.ps1. Same-name files under ComfyUI/models will be overwritten only after confirmation."
}
$manifestPath = Join-Path $bundle "manifest.json"
$manifestJson = $manifest | ConvertTo-Json -Depth 6
[System.IO.File]::WriteAllText($manifestPath, $manifestJson, (New-Object System.Text.UTF8Encoding($false)))
Write-Host ("模型包合计：{0:N2} GiB / {1:N2} GB" -f ($total / 1GB), ($total / 1e9))
Write-Host "清单：$manifestPath"

if ($NoArchive) { return }

$dist = Join-Path $root "dist"
New-Item -ItemType Directory -Force -Path $dist | Out-Null
$base = Join-Path $dist "Anime-Studio-WebUI-v$Version-demo-models.7z"
$sevenZip = (Get-Command 7z -ErrorAction SilentlyContinue).Source
if (-not $sevenZip) {
  $candidate = @("C:\Program Files\7-Zip\7z.exe", "C:\Program Files (x86)\7-Zip\7z.exe") | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
  if ($candidate) { $sevenZip = $candidate }
}
if (-not $sevenZip) { throw "未找到 7z.exe；已准备 bundle/，请手动压缩分卷" }
Push-Location $root
try {
  & $sevenZip a -t7z -mx=0 ("-v{0}m" -f $VolumeMB) $base "bundle" | Out-Null
  if ($LASTEXITCODE -ne 0) { throw "7z 打包失败" }
} finally { Pop-Location }
Get-ChildItem -LiteralPath $dist -Filter "Anime-Studio-WebUI-v$Version-demo-models.7z*" | Sort-Object Name | Select-Object Name, @{n='GB';e={[math]::Round($_.Length/1GB,3)}} | Format-Table -AutoSize
Write-Host "模型分卷完成：$base.*" -ForegroundColor Green
