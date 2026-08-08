import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  base: "./", // relative paths so Electron can load via file://
  // Some browser deps (react-draggable) read process.env.* — shim so they
  // don't throw "process is not defined" and break dragging.
  define: { "process.env.DRAGGABLE_DEBUG": "false" },
  server: { host: "127.0.0.1", port: 5273, strictPort: true },
  build: {
    outDir: "dist",
    emptyOutDir: true,
    rollupOptions: {
      output: {
        manualChunks: {
          // split the heavy charting lib + vendor out of the main app chunk
          charts: ["lightweight-charts"],
          vendor: ["react", "react-dom", "@tanstack/react-query", "zustand", "react-grid-layout"],
        },
      },
    },
  },
});
