@echo off
REM =====================================================================
REM  AI 充值卡网 - Windows 一键安装环境脚本
REM  用法: 双击运行，或命令行执行 setup.bat [-CnMirror] [-SkipTest]
REM    -CnMirror : 使用国内镜像源 (清华 PyPI + npmmirror)
REM    -SkipTest : 安装完成后跳过 pytest 测试
REM =====================================================================
chcp 65001 >nul
cd /d "%~dp0"

echo Starting AI Recharge Shop one-click environment setup...
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0setup.ps1" %*
set EXIT_CODE=%errorlevel%

if %EXIT_CODE% neq 0 (
    echo.
    echo [ERROR] Setup failed with exit code %EXIT_CODE%.
    echo Tip: If network is slow in mainland China, try running: setup.bat -CnMirror
    pause
    exit /b %EXIT_CODE%
)

echo.
pause
