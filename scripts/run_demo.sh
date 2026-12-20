#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/mvp/backend"
FRONTEND_DIR="$ROOT_DIR/mvp/frontend"
VENV_PY="$ROOT_DIR/mvp/.venv/bin/python"

echo "== RevAssure AI Demo Launcher (macOS/Linux) =="

if [ ! -f "$VENV_PY" ]; then
  echo "[1/4] Creating Python virtualenv at mvp/.venv ..."
  python3 -m venv "$ROOT_DIR/mvp/.venv"
fi

echo "[2/4] Installing pinned backend dependencies ..."
"$VENV_PY" -m pip install -q -r "$BACKEND_DIR/requirements.txt"

if [ ! -d "$FRONTEND_DIR/node_modules" ]; then
  echo "[3/4] Installing frontend dependencies (npm install) ..."
  (cd "$FRONTEND_DIR" && npm install)
else
  echo "[3/4] Frontend node_modules already present."
fi

echo "[4/4] Starting FastAPI (:8000) and Next.js (:3000) ..."
(cd "$BACKEND_DIR" && "$VENV_PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000) &
BACK_PID=$!
(cd "$FRONTEND_DIR" && npm run dev -- -p 3000) &
FRONT_PID=$!

trap 'kill "$BACK_PID" "$FRONT_PID" 2>/dev/null || true' EXIT INT TERM

echo "Backend API : http://127.0.0.1:8000/docs"
echo "Frontend UI : http://127.0.0.1:3000"
wait
