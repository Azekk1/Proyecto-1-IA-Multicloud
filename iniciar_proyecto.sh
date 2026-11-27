#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

if [ ! -x "$ROOT_DIR/backend/.venv/bin/python" ]; then
  echo "[ERROR] No se encontró backend/.venv. Ejecuta: cd backend && python3 -m venv .venv && .venv/bin/pip install -r requirements.txt"
  exit 1
fi

if [ ! -d "$ROOT_DIR/frontend/node_modules" ]; then
  echo "[ERROR] No se encontró frontend/node_modules. Ejecuta: cd frontend && npm install"
  exit 1
fi

echo "Iniciando DermaGuard AI..."
(cd "$ROOT_DIR/backend" && .venv/bin/python -m uvicorn main:app --reload --port 8000) &
BACK_PID=$!

(cd "$ROOT_DIR/frontend" && npm run dev) &
FRONT_PID=$!

trap 'kill $BACK_PID $FRONT_PID 2>/dev/null || true' EXIT INT TERM
echo "Backend: http://127.0.0.1:8000 | Frontend: http://localhost:5173"
wait
