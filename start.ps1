param(
  [string]$Python = $env:STUDIO_PYTHON,
  [string]$Comfy = $env:STUDIO_COMFYUI_URL,
  [string]$ComfyRoot = $env:COMFYUI_ROOT,
  [string]$PluginDir = $env:STUDIO_PLUGIN_DIR,
  [string]$HostAddr = $env:STUDIO_HOST,
  [int]$Port = 0,
  [string]$DataDir = $env:STUDIO_DATA_DIR,
  [switch]$NoStartComfyUI
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$configPath = Join-Path $root ".studio.json"
$cfg = $null
if (Test-Path -LiteralPath $configPath) {
  try { $cfg = Get-Content -LiteralPath $configPath -Raw -Encoding UTF8 | ConvertFrom-Json } catch { $cfg = $null }
}

function Test-ComfyRoot([string]$p) {
  if (-not $p) { return $false }
  return (Test-Path -LiteralPath (Join-Path $p "main.py")) -and (Test-Path -LiteralPath (Join-Path $p "custom_nodes"))
}

function Find-ComfyRoot {
  $candidates = @()
  if ($ComfyRoot) { $candidates += $ComfyRoot }
  if ($env:COMFYUI_ROOT) { $candidates += $env:COMFYUI_ROOT }
  if ($cfg -and $cfg.comfyui_root) { $candidates += $cfg.comfyui_root }
  $candidates += @(
    "D:\ComfyUI\ComfyUI-master", "D:\ComfyUI", "C:\ComfyUI",
    (Join-Path $root "ComfyUI"), (Join-Path $root "vendor\ComfyUI"),
    (Join-Path $root "runtime\ComfyUI"), (Join-Path $root "ComfyUI_windows_portable\ComfyUI"),
    (Join-Path $env:USERPROFILE "ComfyUI")
  )
  foreach ($c in $candidates) {
    if ($c -and (Test-ComfyRoot $c)) { return (Resolve-Path -LiteralPath $c).Path }
  }
  return $null
}

$resolvedComfyRoot = Find-ComfyRoot
if (-not $Python) {
  $candidates = @(
    (Join-Path $root ".venv\Scripts\python.exe"),
    (Join-Path $root "venv\Scripts\python.exe")
  )
  if ($cfg -and $cfg.python) { $candidates += $cfg.python }
  if ($resolvedComfyRoot) {
    $parent = Split-Path -Parent $resolvedComfyRoot
    $candidates += @(
      (Join-Path $parent "venv\Scripts\python.exe"),
      (Join-Path $parent "python_embeded\python.exe")
    )
  }
  foreach ($c in $candidates) { if ($c -and (Test-Path -LiteralPath $c)) { $Python = $c; break } }
}
if (-not $Python) { $Python = "python" }
if (-not $Comfy) {
  if ($cfg -and $cfg.comfyui_url) { $Comfy = $cfg.comfyui_url } else { $Comfy = "http://127.0.0.1:8188" }
}
if (-not $HostAddr) { if ($cfg -and $cfg.studio_host) { $HostAddr = $cfg.studio_host } else { $HostAddr = "127.0.0.1" } }
if (-not $Port) { if ($cfg -and $cfg.studio_port) { $Port = [int]$cfg.studio_port } else { $Port = 8200 } }
if (-not $DataDir) { if ($cfg -and $cfg.data_dir) { $DataDir = $cfg.data_dir } else { $DataDir = Join-Path $root "data" } }
if (-not $PluginDir) {
  if ($cfg -and $cfg.plugin_dir) { $PluginDir = $cfg.plugin_dir }
  elseif ($env:STUDIO_PLUGIN_DIR) { $PluginDir = $env:STUDIO_PLUGIN_DIR }
  else {
    $sibling = Join-Path (Split-Path -Parent $root) "ComfyUI-DeepSeek-Prompt"
    if (Test-Path -LiteralPath (Join-Path $sibling "characters.json")) { $PluginDir = $sibling }
    elseif (Test-Path -LiteralPath (Join-Path $root "vendor\ComfyUI-DeepSeek-Prompt\characters.json")) { $PluginDir = Join-Path $root "vendor\ComfyUI-DeepSeek-Prompt" }
    elseif ($resolvedComfyRoot -and (Test-Path -LiteralPath (Join-Path $resolvedComfyRoot "custom_nodes\ComfyUI-DeepSeek-Prompt\characters.json"))) {
      $PluginDir = Join-Path $resolvedComfyRoot "custom_nodes\ComfyUI-DeepSeek-Prompt"
    }
  }
}

$env:STUDIO_COMFYUI_URL = $Comfy
$env:STUDIO_HOST = $HostAddr
$env:STUDIO_PORT = "$Port"
$env:STUDIO_DATA_DIR = $DataDir
if ($PluginDir) { $env:STUDIO_PLUGIN_DIR = $PluginDir }
if ($resolvedComfyRoot) { $env:COMFYUI_ROOT = $resolvedComfyRoot }

function Test-ComfyOnline {
  try {
    $null = Invoke-RestMethod ($Comfy.TrimEnd("/") + "/system_stats") -TimeoutSec 2
    return $true
  } catch { return $false }
}

if (-not (Test-ComfyOnline) -and $resolvedComfyRoot -and -not $NoStartComfyUI) {
  Write-Host "ComfyUI 未运行，尝试自动启动：$resolvedComfyRoot"
  $comfyPy = $null
  $parent = Split-Path -Parent $resolvedComfyRoot
  foreach ($c in @((Join-Path $parent "venv\Scripts\python.exe"), (Join-Path $parent "python_embeded\python.exe"), $Python)) {
    if ($c -and (Test-Path -LiteralPath $c)) { $comfyPy = $c; break }
  }
  if ($comfyPy) {
    $comfyPort = 8188
    try { $u = [Uri]$Comfy; if ($u.Port -gt 0) { $comfyPort = $u.Port } } catch {}
    Start-Process -FilePath $comfyPy -ArgumentList @((Join-Path $resolvedComfyRoot "main.py"), "--listen", "127.0.0.1", "--port", "$comfyPort") -WorkingDirectory $resolvedComfyRoot -WindowStyle Hidden | Out-Null
    $online = $false
    for ($i = 0; $i -lt 60; $i++) {
      Start-Sleep -Seconds 2
      if (Test-ComfyOnline) { $online = $true; break }
    }
    if ($online) { Write-Host "ComfyUI 已启动：$Comfy" -ForegroundColor Green }
    else { Write-Host "ComfyUI 启动超时；Studio 仍会启动，健康页会显示未连接" -ForegroundColor Yellow }
  } else {
    Write-Host "未找到可用于启动 ComfyUI 的 Python；请手动启动 ComfyUI" -ForegroundColor Yellow
  }
} elseif (-not (Test-ComfyOnline)) {
  Write-Host "ComfyUI 当前未连接：$Comfy（Studio 仍可启动，生成任务会失败）" -ForegroundColor Yellow
}

Write-Host "Anime Studio WebUI: http://${HostAddr}:$Port  (ComfyUI: $Comfy)"
Write-Host "Python: $Python"
if ($resolvedComfyRoot) { Write-Host "ComfyUI 目录: $resolvedComfyRoot" }
if ($PluginDir) { Write-Host "插件目录: $PluginDir" }

Push-Location $root
try {
  & $Python -m uvicorn app.main:app --host $HostAddr --port $Port
} finally {
  Pop-Location
}
