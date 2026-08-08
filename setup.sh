#!/usr/bin/env bash
# OpenTerminal — one-command setup for a fresh machine.
# Requires: Python 3.11+ and Node 18+ already installed.
set -e
cd "$(dirname "$0")"
echo "◈ OpenTerminal setup"

# ── backend ──
echo "→ Python backend venv + deps…"
python3 -m venv backend/.venv
backend/.venv/bin/python -m pip install --upgrade pip -q
backend/.venv/bin/python -m pip install -r backend/requirements.txt

# ── frontend ──
echo "→ Frontend deps…"
( cd frontend && npm install )

# ── electron / orchestration ──
echo "→ Electron + orchestration deps…"
npm install

echo ""
echo "✓ Setup complete. Start it with:  ./run.sh"
echo "  (or see README.md for running the 3 pieces individually)"
