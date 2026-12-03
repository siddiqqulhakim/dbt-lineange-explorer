#!/usr/bin/env bash
# Menjalankan dbt Lineage Explorer (backend FastAPI + frontend Vite).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND="$ROOT/backend"
WEB="$ROOT/web"
SKIP_INSTALL="${SKIP_INSTALL:-0}"

step() { printf '\033[36m==> %s\033[0m\n' "$1"; }

PYTHON_BIN="${PYTHON_BIN:-python3}"
if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  PYTHON_BIN=python
fi

if [ ! -x "$BACKEND/.venv/bin/python" ]; then
  step "Membuat virtual environment backend (.venv)"
  "$PYTHON_BIN" -m venv "$BACKEND/.venv"
fi

if [ "$SKIP_INSTALL" != "1" ]; then
  step "Memasang dependensi backend"
  "$BACKEND/.venv/bin/python" -m pip install --quiet --upgrade pip
  "$BACKEND/.venv/bin/python" -m pip install --quiet -r "$BACKEND/requirements.txt"
fi

if [ ! -d "$WEB/node_modules" ]; then
  step "Memasang dependensi frontend (npm install)"
  (cd "$WEB" && npm install --no-audit --no-fund)
fi

pids=()

cleanup() {
  for pid in "${pids[@]:-}"; do
    [ -n "${pid:-}" ] && kill "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT INT TERM

step "Menjalankan backend FastAPI di http://localhost:8000"
(cd "$BACKEND" && ./.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000) &
pids+=($!)

step "Menjalankan frontend Vite di http://localhost:5173"
(cd "$WEB" && npm run dev) &
pids+=($!)

printf '\n\033[32m  dbt Lineage Explorer siap dipakai:\033[0m\n'
printf '    Frontend : http://localhost:5173\n'
printf '    Backend  : http://localhost:8000  (dokumentasi: /docs)\n'
printf '  Tekan Ctrl+C untuk menghentikan.\n\n'

wait
