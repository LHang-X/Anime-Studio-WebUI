param(
  [string]$Version = "",
  [string]$OutDir = "",
  [switch]$NoPlugin
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
if (-not $Version) {
  $m = Select-String -Path (Join-Path $root "app\main.py") -Pattern 'APP_VERSION\s*=\s*"([^"]+)"' | Select-Object -First 1
  $Version = if ($m -and $m.Matches.Count -gt 0) { $m.Matches[0].Groups[1].Value } else { "dev" }
}
if (-not $OutDir) { $OutDir = Join-Path $root "dist" }
New-Item -ItemType Directory -Force -Path $OutDir | Out-Null

$stage = Join-Path $env:TEMP ("studio-package-" + [Guid]::NewGuid().ToString("N"))
$stageRoot = Join-Path $stage "Anime-Studio-WebUI"
New-Item -ItemType Directory -Force -Path $stageRoot | Out-Null

$items = @("app", "web", "scripts", "docs", "tests", "start.ps1", "install.ps1", "package.ps1", "package_models.ps1", "requirements.txt", "requirements-vector.txt", "README.md", "BEFORE_DOWNLOAD.md", "CHANGELOG.md", ".env.example", ".gitignore")
foreach ($it in $items) {
  $src = Join-Path $root $it
  if (Test-Path -LiteralPath $src) {
    Copy-Item -LiteralPath $src -Destination $stageRoot -Recurse -Force
  }
}
# Remove caches/logs from studio copy
Get-ChildItem -Path $stageRoot -Recurse -Force -ErrorAction SilentlyContinue |
  Where-Object { $_.Name -in @("__pycache__", ".pytest_cache") -or $_.Extension -in @(".pyc", ".log") } |
  Remove-Item -Recurse -Force -ErrorAction SilentlyContinue

# Clean plugin copy (no model weights, no user data, no git)
if (-not $NoPlugin) {
  $pluginSrc = Join-Path (Split-Path -Parent $root) "ComfyUI-DeepSeek-Prompt"
  if (Test-Path -LiteralPath (Join-Path $pluginSrc "characters.json")) {
    $pluginDst = Join-Path $stageRoot "vendor\ComfyUI-DeepSeek-Prompt"
    New-Item -ItemType Directory -Force -Path $pluginDst | Out-Null
    Get-ChildItem -LiteralPath $pluginSrc -Force | Where-Object {
      $_.Name -notin @(".git", "__pycache__", "data", "outputs", "backups", "test_outputs", ".env", "*.log", "*.pyc")
    } | ForEach-Object {
      if ($_.PSIsContainer) {
        if ($_.Name -notin @("__pycache__", "data", "outputs", "webui_outputs", "backups", "test_outputs", "models", "loras")) {
          Copy-Item -LiteralPath $_.FullName -Destination $pluginDst -Recurse -Force
        }
      } else {
        Copy-Item -LiteralPath $_.FullName -Destination $pluginDst -Force
      }
    }
    Get-ChildItem -Path $pluginDst -Recurse -Force -ErrorAction SilentlyContinue |
      Where-Object { $_.Name -eq "__pycache__" -or $_.Extension -in @(".pyc", ".log", ".db", ".sqlite") } |
      Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
  } else {
    Write-Host "未找到插件源目录，打包仅包含 Studio。" -ForegroundColor Yellow
  }
}

# Secret scan + private-data scan
$textExt = @(".py", ".js", ".md", ".json", ".txt", ".ps1", ".toml", ".yml", ".yaml", ".css", ".html")
$secretPatterns = @("sk-[A-Za-z0-9_-]{20,}", "AIza[0-9A-Za-z_-]{20,}", "Bearer\s+[A-Za-z0-9._-]{24,}")
$leaks = @()
Get-ChildItem -Path $stageRoot -Recurse -File -Force | Where-Object { $_.Extension -in $textExt -and $_.Length -lt 5MB } | ForEach-Object {
  $text = Get-Content -LiteralPath $_.FullName -Raw -Encoding UTF8 -ErrorAction SilentlyContinue
  foreach ($pat in $secretPatterns) {
    if ($text -match $pat) { $leaks += "$($_.FullName) matches secret pattern" }
  }
  if ($_.Name -in @(".env", "ai_config.json", "studio.db", ".studio.json")) { $leaks += "private file: $($_.FullName)" }
}
if ($leaks.Count -gt 0) {
  $leaks | ForEach-Object { Write-Host $_ -ForegroundColor Red }
  Remove-Item -Recurse -Force $stage -ErrorAction SilentlyContinue
  throw "打包中止：检测到可能的密钥或私有数据"
}

# Ensure no history/private paths survived
$forbidden = Get-ChildItem -Path $stageRoot -Recurse -Force -ErrorAction SilentlyContinue |
  Where-Object { $_.FullName -match '\\(data|backups|\.deps|\.venv|runtime|test_outputs|outputs)\\' -or $_.Name -in @(".studio.json", "ai_config.json", "studio.db") }
if ($forbidden) {
  $forbidden | ForEach-Object { Write-Host $_.FullName -ForegroundColor Red }
  Remove-Item -Recurse -Force $stage -ErrorAction SilentlyContinue
  throw "打包中止：发现私有数据/历史目录"
}

$zip = Join-Path $OutDir ("Anime-Studio-WebUI-v$Version-clean.zip")
if (Test-Path -LiteralPath $zip) { Remove-Item -LiteralPath $zip -Force }
Compress-Archive -Path (Join-Path $stage "Anime-Studio-WebUI") -DestinationPath $zip -CompressionLevel Optimal
Remove-Item -Recurse -Force $stage -ErrorAction SilentlyContinue

Add-Type -AssemblyName System.IO.Compression.FileSystem
$archive = [System.IO.Compression.ZipFile]::OpenRead($zip)
$names = $archive.Entries | ForEach-Object { $_.FullName }
$archive.Dispose()
$bad = $names | Where-Object { $_ -match '(^|/)(data|backups|\.deps|\.deps-vector|\.venv|runtime|test_outputs|outputs|webui_outputs)(/|$)' -or $_ -match 'ai_config\.json$|studio\.db$|\.studio\.json$|\.env$|\.log$' }
if ($bad) { throw ("zip 发现不应打包的条目：" + ($bad -join ", ")) }
Write-Host "打包完成：$zip" -ForegroundColor Green
Write-Host "条目数：$($names.Count)，大小：$([math]::Round((Get-Item $zip).Length / 1KB, 1)) KB"
Write-Host "已排除：data/（账号/任务历史/图片/数据集）、backups/、.studio.json、.deps/、.venv/、私有 LoRA 备份、测试输出、日志、API Key 配置"
Write-Host "包含：Studio 源码、安装/启动脚本、文档、测试、清理过的插件源（vendor/ComfyUI-DeepSeek-Prompt）"
