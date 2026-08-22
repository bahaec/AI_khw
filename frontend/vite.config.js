import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// FastAPI (civilization_os/server.py) serves the built app in production
// (`npm run build` -> frontend/dist, mounted at /assets + / by the server).
// In dev, `npm run dev` runs Vite on :5173 and proxies API/WS calls through
// to the FastAPI backend on :8000 so you get hot reload against a real sim.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://localhost:8000",
      "/ws": { target: "ws://localhost:8000", ws: true },
    },
  },
  build: {
    outDir: "dist",
    emptyOutDir: true,
  },
});
