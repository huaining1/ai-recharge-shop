<#
.SYNOPSIS
    One-click environment setup script for AI Recharge Shop (Windows PowerShell).
.DESCRIPTION
    Checks Python & Node.js, creates backend\.venv, installs Python & Node dependencies,
    initializes backend\.env with a secure random JWT_SECRET, and runs backend tests.
.PARAMETER CnMirror
    Use Chinese mirrors (Tsinghua PyPI + npmmirror) if official registries are slow.
.PARAMETER SkipTest
    Skip running pytest verification at the end.
#>
param(
    [switch]$CnMirror,
    [switch]$SkipTest
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
$BackendDir = Join-Path $Root "backend"
$FrontendDir = Join-Path $Root "frontend"
$VenvDir = Join-Path $BackendDir ".venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$EnvExample = Join-Path $BackendDir ".env.example"
$EnvFile = Join-Path $BackendDir ".env"

function Write-Step($msg) {
    Write-Host "`n==> $msg" -ForegroundColor Cyan
}

function Find-Python {
    $candidates = @(
        @{ Cmd = "python"; Args = @() },
        @{ Cmd = "py"; Args = @("-3") },
        @{ Cmd = "py"; Args = @("-3.12") },
        @{ Cmd = "py"; Args = @("-3.11") }
    )
    foreach ($c in $candidates) {
        if (Get-Command $c.Cmd -ErrorAction SilentlyContinue) {
            try {
                $verStr = & $c.Cmd @($c.Args + @("-c", "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')")) 2>$null
                if ($LASTEXITCODE -eq 0 -and $verStr) {
                    $parts = $verStr.Trim().Split(".")
                    $maj = [int]$parts[0]
                    $min = [int]$parts[1]
                    if ($maj -eq 3 -and $min -ge 10) {
                        return $c
                    }
                }
            } catch {
                continue
            }
        }
    }
    return $null
}

Write-Host "=================================================" -ForegroundColor Cyan
Write-Host "  AI Recharge Shop - One-Click Environment Setup " -ForegroundColor Cyan
Write-Host "=================================================" -ForegroundColor Cyan

Write-Step "1/5 Checking Python (>= 3.10) & Node.js (>= 18)..."
$pyInfo = Find-Python
if (-not $pyInfo) {
    Write-Host "[ERROR] Python 3.10+ not found. Please install Python 3.10+ from https://www.python.org/downloads/ and check 'Add Python to PATH'." -ForegroundColor Red
    exit 1
}
$pyFullVer = & $pyInfo.Cmd @($pyInfo.Args + @("--version"))
Write-Host "Found $pyFullVer" -ForegroundColor Green

if (-not (Get-Command "node" -ErrorAction SilentlyContinue)) {
    Write-Host "[ERROR] Node.js not found. Please install Node.js 18+ from https://nodejs.org/." -ForegroundColor Red
    exit 1
}
$nodeVer = (& node --version).Trim()
$nodeMajor = [int]($nodeVer.TrimStart("v").Split(".")[0])
if ($nodeMajor -lt 18) {
    Write-Host "[ERROR] Node.js $nodeVer is too old. Please upgrade to Node.js 18+." -ForegroundColor Red
    exit 1
}
$npmVer = (& npm --version).Trim()
Write-Host "Found Node.js $nodeVer, npm $npmVer" -ForegroundColor Green

Write-Step "2/5 Preparing Python virtual environment (backend\.venv)..."
if (-not (Test-Path $VenvPython)) {
    Write-Host "Creating virtual environment..."
    & $pyInfo.Cmd @($pyInfo.Args + @("-m", "venv", $VenvDir))
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[ERROR] Failed to create virtual environment." -ForegroundColor Red
        exit 1
    }
} else {
    Write-Host "Virtual environment already exists, reusing $VenvDir" -ForegroundColor DarkGray
}

Write-Step "3/5 Installing Python backend dependencies..."
$pipArgs = @("-m", "pip", "install", "--upgrade", "pip")
$reqArgs = @("-m", "pip", "install", "-r", (Join-Path $BackendDir "requirements.txt"))
if ($CnMirror) {
    Write-Host "Using Tsinghua PyPI mirror..." -ForegroundColor Yellow
    $pipArgs += @("-i", "https://pypi.tuna.tsinghua.edu.cn/simple")
    $reqArgs += @("-i", "https://pypi.tuna.tsinghua.edu.cn/simple")
}
& $VenvPython @pipArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& $VenvPython @reqArgs
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Step "4/5 Checking backend\.env configuration..."
if (-not (Test-Path $EnvFile)) {
    if (Test-Path $EnvExample) {
        $content = Get-Content -Path $EnvExample -Raw -Encoding UTF8
        $randomSecret = -join ((48..57) + (65..90) + (97..122) | Get-Random -Count 48 | ForEach-Object { [char]$_ })
        $content = $content -replace "JWT_SECRET=please-change-this-to-a-long-random-string", "JWT_SECRET=$randomSecret"
        [System.IO.File]::WriteAllText($EnvFile, $content, (New-Object System.Text.UTF8Encoding $false))
        Write-Host "Created backend\.env from .env.example with a random JWT_SECRET." -ForegroundColor Green
    } else {
        Write-Host "[WARN] backend\.env.example not found, skipping .env creation." -ForegroundColor Yellow
    }
} else {
    Write-Host "backend\.env already exists, keeping your current configuration." -ForegroundColor DarkGray
}

Write-Step "5/5 Installing Vue 3 frontend dependencies..."
Push-Location $FrontendDir
try {
    $npmArgs = @()
    if (Test-Path (Join-Path $FrontendDir "package-lock.json")) {
        if (Test-Path (Join-Path $FrontendDir "node_modules")) {
            $npmArgs += "install"
        } else {
            $npmArgs += "ci"
        }
    } else {
        $npmArgs += "install"
    }
    if ($CnMirror) {
        Write-Host "Using npmmirror registry..." -ForegroundColor Yellow
        $npmArgs += @("--registry", "https://registry.npmmirror.com")
    }
    & npm @npmArgs
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
} finally {
    Pop-Location
}

if (-not $SkipTest) {
    Write-Step "Running backend unit tests (pytest)..."
    Push-Location $BackendDir
    try {
        & $VenvPython -m pytest -q
        if ($LASTEXITCODE -ne 0) {
            Write-Host "[WARN] Some backend tests failed. Please inspect the output above." -ForegroundColor Yellow
            exit $LASTEXITCODE
        }
    } finally {
        Pop-Location
    }
}

Write-Host "`n=================================================" -ForegroundColor Green
Write-Host "  Setup completed successfully!" -ForegroundColor Green
Write-Host "=================================================" -ForegroundColor Green
Write-Host "Next steps:" -ForegroundColor White
Write-Host "  1. (Optional) Edit backend\.env to customize ADMIN_USERNAME / ADMIN_PASSWORD"
Write-Host "  2. Run .\start-dev.ps1 (or double-click start-dev.bat) to start both servers"
Write-Host "     - Storefront : http://localhost:5173/"
Write-Host "     - Admin Panel: http://localhost:5173/admin"
Write-Host "     - API Docs   : http://127.0.0.1:8000/docs"
