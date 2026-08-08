#!/usr/bin/env bash
# Launch OpenTerminal: backend (:8717) + vite (:5273) + electron shell.
set -e
cd "$(dirname "$0")"

PYBIN="backend/.venv/bin/python"
[ -f "$PYBIN" ] || PYBIN="backend/.venv/Scripts/python.exe"   # Windows
if [ ! -f "$PYBIN" ]; then echo "Run ./setup.sh first."; exit 1; fi

cleanup() { kill $(jobs -p) 2>/dev/null; }
trap cleanup EXIT

echo "→ backend  :8717"
( cd backend && ../"$PYBIN" -m uvicorn app.main:app --host 127.0.0.1 --port 8717 --log-level warning ) &

echo "→ frontend :5273"
( cd frontend && node_modules/.bin/vite --port 5273 --strictPort ) &

# wait for vite, then launch electron
until curl -s -o /dev/null http://127.0.0.1:5273/ 2>/dev/null; do sleep 0.5; done
echo "→ electron"
./node_modules/.bin/electron .
