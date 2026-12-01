#!/usr/bin/env bash
# =====================================================================
#  AI 充值卡网 - Linux / macOS / Git Bash 一键启动开发环境
#  用法: ./start-dev.sh （缺少依赖时会自动先运行 setup.sh）
# =====================================================================
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
FRONTEND_DIR="$ROOT_DIR/frontend"
VENV_DIR="$BACKEND_DIR/.venv"

if [ ! -d "$VENV_DIR" ] || [ ! -d "$FRONTEND_DIR/node_modules" ] || [ ! -f "$BACKEND_DIR/.env" ]; then
  echo "Detected incomplete environment. Running setup.sh first..."
  "$ROOT_DIR/setup.sh" --skip-test
fi

if [ -x "$VENV_DIR/Scripts/python.exe" ]; then
  VENV_PYTHON="$VENV_DIR/Scripts/python.exe"
else
  VENV_PYTHON="$VENV_DIR/bin/python"
fi

cleanup() {
  echo ""
  echo "Stopping dev servers..."
  kill "${BACKEND_PID:-0}" "${FRONTEND_PID:-0}" 2>/dev/null || true
}
trap cleanup EXIT INT TERM

echo "Starting FastAPI backend (http://127.0.0.1:8000)..."
(cd "$BACKEND_DIR" && "$VENV_PYTHON" -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000) &
BACKEND_PID=$!

echo "Starting Vue 3 frontend (http://localhost:5173)..."
(cd "$FRONTEND_DIR" && npm run dev) &
FRONTEND_PID=$!

echo ""
echo "  - Customer Storefront : http://localhost:5173/"
echo "  - Admin Dashboard     : http://localhost:5173/admin"
echo "  - Backend API Docs    : http://127.0.0.1:8000/docs"
echo "Press Ctrl+C to stop both servers."

wait
