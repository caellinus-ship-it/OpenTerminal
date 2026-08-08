// Expose the backend base URL to the renderer. Keys never cross this bridge —
// they live only in the Python process via .env.
const { contextBridge } = require("electron");

contextBridge.exposeInMainWorld("__OPENTERMINAL_API__", "http://127.0.0.1:8717");
