@echo off
REM =====================================================================
REM  AI 充值卡网 - Windows 一键启动前后端开发环境
REM  用法: 双击运行（若缺少 .venv/.env/node_modules 会自动先执行安装）
REM =====================================================================
chcp 65001 >nul
cd /d "%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0start-dev.ps1"
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Failed to start dev servers.
    pause
    exit /b %errorlevel%
)
