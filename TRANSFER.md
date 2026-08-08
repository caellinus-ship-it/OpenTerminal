# Transferring OpenTerminal to another computer

This folder is the full **source** (no dependencies — they're reinstalled on the
new machine, since `node_modules`/`.venv` are platform-specific).

## 1. Prerequisites on the new machine
- **Python 3.11+**  (`python3 --version`)
- **Node 18+**      (`node --version`)

## 2. Copy this whole `bloomber-share` folder over
USB, AirDrop, cloud drive, or zip it. It's < 1 MB. The `.env` (your Alpaca paper
keys) is included so it works immediately.

## 3. Install everything (one command)
```bash
cd bloomber-share
./setup.sh
```
(First time only. Takes a few minutes — installs Python + Node deps.)

## 4. Run it
```bash
./run.sh
```
Launches the backend, the frontend dev server, and the desktop window together.
Close the window to stop everything.

## Notes
- **Windows:** run the commands manually (`python -m venv`, `pip install -r
  backend\requirements.txt`, `npm install` in `frontend` and root, then
  `npm run dev`). The venv python is at `backend\.venv\Scripts\python.exe`.
- **Data sources:** all free. The only key in `.env` is your Alpaca **paper**
  account. Add a free `FRED_API_KEY` to light up the macro/yield-curve panels
  (see `DATA_SOURCES.md`).
- **Optional:** to package a standalone installable app, run `npm run build:app`.
