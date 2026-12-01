<#
.SYNOPSIS
    一键启动 AI 充值卡网前后端开发环境 (FastAPI :8000 + Vite :5173)
.DESCRIPTION
    若检测到 backend\.venv、backend\.env 或 frontend\node_modules 缺失，
    会自动先调用 setup.ps1 完成环境配置，随后分别在新窗口启动后端与前端。
#>
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $Root "backend"
$FrontendDir = Join-Path $Root "frontend"
$UvicornExe = Join-Path $BackendDir ".venv\Scripts\uvicorn.exe"
$NodeModules = Join-Path $FrontendDir "node_modules"
$EnvFile = Join-Path $BackendDir ".env"

if (-not (Test-Path $UvicornExe) -or -not (Test-Path $NodeModules) -or -not (Test-Path $EnvFile)) {
    Write-Host "Detected incomplete environment. Running setup.ps1 first..." -ForegroundColor Yellow
    & (Join-Path $Root "setup.ps1") -SkipTest
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] Automatic environment setup failed." -ForegroundColor Red
        exit $LASTEXITCODE
    }
}

Write-Host "Starting FastAPI backend (http://127.0.0.1:8000)..." -ForegroundColor Cyan
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$BackendDir'; .\.venv\Scripts\uvicorn.exe app.main:app --reload --host 0.0.0.0 --port 8000"

Write-Host "Starting Vue 3 frontend (http://localhost:5173)..." -ForegroundColor Green
Start-Process powershell -ArgumentList "-NoExit", "-Command", "cd '$FrontendDir'; npm run dev"

Write-Host ""
Write-Host "Servers launched in new windows:" -ForegroundColor White
Write-Host "  - Customer Storefront : http://localhost:5173/" -ForegroundColor Green
Write-Host "  - Admin Dashboard     : http://localhost:5173/admin" -ForegroundColor Cyan
Write-Host "  - Backend API Docs    : http://127.0.0.1:8000/docs" -ForegroundColor DarkGray
