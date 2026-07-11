# Builds the single-file Windows exe: fresh frontend build, then PyInstaller.
# Run from anywhere; paths below are resolved relative to this script.
#
# Usage:
#   backend\scripts\build_exe.ps1
#
# Requires: node/npm on PATH, and pyinstaller installed in backend\.venv
# (pip install pyinstaller).

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Resolve-Path (Join-Path $ScriptDir "..")
$FrontendDir = Resolve-Path (Join-Path $BackendDir "..\frontend")

Write-Host "==> Building frontend (npm run build)..."
Push-Location $FrontendDir
try {
    npm run build
    if ($LASTEXITCODE -ne 0) { throw "npm run build failed with exit code $LASTEXITCODE" }
} finally {
    Pop-Location
}

Write-Host "==> Running PyInstaller (backend/poker_assistant.spec)..."
Push-Location $BackendDir
try {
    & ".venv\Scripts\python.exe" -m PyInstaller poker_assistant.spec
    if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed with exit code $LASTEXITCODE" }
} finally {
    Pop-Location
}

$ExePath = Join-Path $BackendDir "dist\PokerAIAssistant.exe"
if (Test-Path $ExePath) {
    $Size = (Get-Item $ExePath).Length
    $SizeMb = [math]::Round($Size / 1MB, 1)
    Write-Host "==> Built: $ExePath ($SizeMb MB)"
} else {
    throw "Build finished but expected output not found at $ExePath"
}
