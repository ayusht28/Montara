import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

const API = process.env.MONTARA_API ?? "http://127.0.0.1:8000";

export default defineConfig({
  plugins: [react(), tailwindcss()],
  build: {
    outDir: "dist",
    // Never inline fonts or images as data: URIs, so the CSP can stay at 'self'.
    assetsInlineLimit: 0,
    sourcemap: false,
  },
  server: {
    host: "127.0.0.1",
    port: 5173,
    proxy: {
      "/api": {
        target: API,
        changeOrigin: true,
        // The API checks Origin; in development the browser origin is the Vite server.
        headers: { origin: API },
      },
    },
  },
});
