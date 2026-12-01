#!/usr/bin/env bash
# =====================================================================
#  AI 充值卡网 - Linux / macOS / Git Bash 一键安装环境脚本
#  用法: ./setup.sh [--cn-mirror] [--skip-test]
#    --cn-mirror : 使用国内镜像源 (清华 PyPI + npmmirror)
#    --skip-test : 安装完成后跳过 pytest 测试
# =====================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_DIR="$BACKEND_DIR/.venv"

USE_CN_MIRROR=0
SKIP_TEST=0

for arg in "$@"; do
  case "$arg" in
    --cn-mirror) USE_CN_MIRROR=1 ;;
    --skip-test) SKIP_TEST=1 ;;
    *) echo "Unknown option: $arg" >&2; exit 1 ;;
  esac
done

echo "================================================="
echo "  AI Recharge Shop - One-Click Environment Setup "
echo "================================================="

find_python() {
  for cmd in python3 python; do
    if command -v "$cmd" >/dev/null 2>&1; then
      if "$cmd" -c "import sys; assert sys.version_info >= (3, 10)" >/dev/null 2>&1; then
        echo "$cmd"
        return 0
      fi
    fi
  done
  return 1
}

echo ""
echo "==> 1/5 Checking Python (>= 3.10) & Node.js (>= 18)..."
PY_CMD="$(find_python || true)"
if [ -z "$PY_CMD" ]; then
  echo "[ERROR] Python 3.10+ is required." >&2
  exit 1
fi
echo "Found $($PY_CMD --version)"

if ! command -v node >/dev/null 2>&1 || ! command -v npm >/dev/null 2>&1; then
  echo "[ERROR] Node.js 18+ and npm are required." >&2
  exit 1
fi
echo "Found Node.js $(node --version), npm $(npm --version)"

echo ""
echo "==> 2/5 Preparing Python virtual environment (backend/.venv)..."
if [ ! -d "$VENV_DIR" ]; then
  "$PY_CMD" -m venv "$VENV_DIR"
fi

if [ -x "$VENV_DIR/Scripts/python.exe" ]; then
  VENV_PYTHON="$VENV_DIR/Scripts/python.exe"
elif [ -x "$VENV_DIR/bin/python" ]; then
  VENV_PYTHON="$VENV_DIR/bin/python"
else
  echo "[ERROR] Could not locate python inside $VENV_DIR" >&2
  exit 1
fi

echo ""
echo "==> 3/5 Installing Python backend dependencies..."
PIP_INDEX_ARG=()
if [ "$USE_CN_MIRROR" -eq 1 ]; then
  echo "Using Tsinghua PyPI mirror..."
  PIP_INDEX_ARG=(-i "https://pypi.tuna.tsinghua.edu.cn/simple")
fi
"$VENV_PYTHON" -m pip install --upgrade pip "${PIP_INDEX_ARG[@]}"
"$VENV_PYTHON" -m pip install -r "$BACKEND_DIR/requirements.txt" "${PIP_INDEX_ARG[@]}"

echo ""
echo "==> 4/5 Checking backend/.env configuration..."
if [ ! -f "$BACKEND_DIR/.env" ] && [ -f "$BACKEND_DIR/.env.example" ]; then
  RAND_SECRET="$("$VENV_PYTHON" -c "import secrets; print(secrets.token_urlsafe(36))")"
  "$VENV_PYTHON" -c "
from pathlib import Path
src = Path(r'$BACKEND_DIR/.env.example').read_text(encoding='utf-8')
src = src.replace('JWT_SECRET=please-change-this-to-a-long-random-string', 'JWT_SECRET=$RAND_SECRET')
Path(r'$BACKEND_DIR/.env').write_text(src, encoding='utf-8')
"
  echo "Created backend/.env with random JWT_SECRET."
else
  echo "backend/.env already exists."
fi

echo ""
echo "==> 5/5 Installing Vue 3 frontend dependencies..."
cd "$FRONTEND_DIR"
NPM_ARGS=()
if [ -f "package-lock.json" ] && [ ! -d "node_modules" ]; then
  NPM_ARGS+=(ci)
else
  NPM_ARGS+=(install)
fi
if [ "$USE_CN_MIRROR" -eq 1 ]; then
  NPM_ARGS+=(--registry "https://registry.npmmirror.com")
fi
npm "${NPM_ARGS[@]}"

if [ "$SKIP_TEST" -eq 0 ]; then
  echo ""
  echo "==> Running backend unit tests (pytest)..."
  cd "$BACKEND_DIR"
  "$VENV_PYTHON" -m pytest -q
fi

echo ""
echo "Setup completed! Start dev servers with: ./start-dev.sh"
