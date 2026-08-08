// Electron shell — launches the FastAPI Python backend as a sidecar, waits for
// its health check, then loads the React frontend.
const { app, BrowserWindow, shell } = require("electron");
const { spawn } = require("child_process");
const path = require("path");
const http = require("http");

const isDev = !app.isPackaged;
const BACKEND_PORT = 8717;
const ROOT = path.resolve(__dirname, "..");

let backend = null;
let win = null;

function startBackend() {
  const py = process.platform === "win32"
    ? path.join(ROOT, "backend", ".venv", "Scripts", "python.exe")
    : path.join(ROOT, "backend", ".venv", "bin", "python");

  backend = spawn(py, ["-m", "uvicorn", "app.main:app",
    "--host", "127.0.0.1", "--port", String(BACKEND_PORT), "--log-level", "warning"], {
    cwd: path.join(ROOT, "backend"),
    stdio: "inherit",
    env: { ...process.env },
  });
  backend.on("exit", (code) => console.log(`[backend] exited ${code}`));
}

function waitForHealth(retries = 40) {
  return new Promise((resolve, reject) => {
    const tick = (n) => {
      const req = http.get(
        { host: "127.0.0.1", port: BACKEND_PORT, path: "/api/system/health", timeout: 1000 },
        (res) => (res.statusCode === 200 ? resolve() : retry(n))
      );
      req.on("error", () => retry(n));
      req.on("timeout", () => { req.destroy(); retry(n); });
    };
    const retry = (n) => (n <= 0 ? reject(new Error("backend timeout")) : setTimeout(() => tick(n - 1), 400));
    tick(retries);
  });
}

async function createWindow() {
  win = new BrowserWindow({
    width: 1680, height: 1000, minWidth: 1100, minHeight: 700,
    backgroundColor: "#0a0b0e",
    title: "OpenTerminal",
    webPreferences: { preload: path.join(__dirname, "preload.js"), contextIsolation: true },
  });

  // Splash text while the sidecar boots
  win.loadURL("data:text/html," + encodeURIComponent(
    `<body style="background:#0a0b0e;color:#f5a623;font-family:monospace;display:flex;align-items:center;justify-content:center;height:100vh;margin:0">
       <div>◈ OpenTerminal — starting backend…</div></body>`));

  // Forward renderer console + page errors to the main stdout (task log) so we
  // can diagnose UI issues that only show in the renderer DevTools.
  win.webContents.on("console-message", (_e, level, message) => {
    console.log(`[renderer:${level}] ${message}`);
  });
  win.webContents.on("render-process-gone", (_e, d) => console.log("[renderer GONE]", JSON.stringify(d)));
  win.webContents.on("unresponsive", () => console.log("[renderer unresponsive]"));

  // Research links (target=_blank) open in the user's real browser instead of a
  // chromeless Electron window. Keep the app itself from navigating away.
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:\/\//.test(url)) { shell.openExternal(url); return { action: "deny" }; }
    return { action: "allow" };
  });
  win.webContents.on("will-navigate", (e, url) => {
    const appUrl = isDev ? "http://127.0.0.1:5273" : "file://";
    if (!url.startsWith(appUrl)) { e.preventDefault(); shell.openExternal(url); }
  });

  try {
    await waitForHealth();
  } catch (e) {
    console.error(e);
  }

  if (isDev) {
    await win.loadURL("http://127.0.0.1:5273");
  } else {
    await win.loadFile(path.join(ROOT, "frontend", "dist", "index.html"));
  }
}

app.whenReady().then(async () => {
  startBackend();
  await createWindow();
  app.on("activate", () => {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

app.on("window-all-closed", () => {
  if (backend) backend.kill();
  if (process.platform !== "darwin") app.quit();
});

app.on("before-quit", () => { if (backend) backend.kill(); });
