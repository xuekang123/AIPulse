# AI Pulse Agent 一键启动（Windows / PowerShell）
# 用法：在 ai-pulse 目录下执行  pwsh -File .\start-dev.ps1

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$backend = Join-Path $root "backend"
$frontend = Join-Path $root "frontend"
$venv = Join-Path $backend ".venv"
$python = Join-Path $venv "Scripts\python.exe"

if (-not (Test-Path $python)) {
    Write-Host "[1/3] 创建后端虚拟环境 ..." -ForegroundColor Cyan
    python -m venv $venv
    & $python -m pip install --upgrade pip | Out-Null
    & $python -m pip install -r (Join-Path $backend "requirements.txt")
}

if (-not (Test-Path (Join-Path $frontend "node_modules"))) {
    Write-Host "[2/3] 安装前端依赖 ..." -ForegroundColor Cyan
    Push-Location $frontend
    npm install
    Pop-Location
}

Write-Host "[3/3] 启动前后端 ..." -ForegroundColor Cyan
Start-Process pwsh -ArgumentList "-NoExit", "-Command", "Set-Location '$backend'; & '$python' -m uvicorn app.main:app --reload --port 8000"
Start-Process pwsh -ArgumentList "-NoExit", "-Command", "Set-Location '$frontend'; npm run dev"

Write-Host "后端: http://127.0.0.1:8000/docs    前端: http://127.0.0.1:5173" -ForegroundColor Green
Write-Host "首次打开看板若无数据，点页面右上角「刷新数据」，或在后端执行 POST /api/digest/refresh" -ForegroundColor Yellow
