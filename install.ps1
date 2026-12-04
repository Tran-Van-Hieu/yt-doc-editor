$ErrorActionPreference = "Stop"

$srcRoot = $PSScriptRoot
$pluginDir = Join-Path $HOME ".gemini\config\plugins\yt-doc-editor"

Write-Host "[install] Installing yt-doc-editor v3.0.0 to $pluginDir"
New-Item -ItemType Directory -Force -Path $pluginDir | Out-Null

foreach ($item in @("plugin.json", "README.md", "assets", "rules", "skills", "engine")) {
    $srcItem = Join-Path $srcRoot $item
    if (-not (Test-Path $srcItem)) {
        throw "Missing required plugin item: $srcItem"
    }
    $dstItem = Join-Path $pluginDir $item
    if (Test-Path $dstItem) {
        Remove-Item $dstItem -Recurse -Force
    }
    Copy-Item -Path $srcItem -Destination $dstItem -Recurse -Force
}

$manifest = Join-Path $pluginDir "plugin.json"
if (-not (Test-Path $manifest)) {
    throw "Installation verification failed: missing $manifest"
}

Write-Host ""
Write-Host "[OK] yt-doc-editor installed successfully!" -ForegroundColor Green
Write-Host "Plugin path : $pluginDir"
Write-Host "Next steps  :"
Write-Host "  1. Restart Antigravity IDE (or start a new chat)."
Write-Host "  2. Ask Antigravity: 'Kiem tra may moi bang yt-doc-editor'"
Write-Host "     (The plugin will auto-scan CapCut PC and install/ask for any missing tools.)"
