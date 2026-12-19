import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig } from "vite";

export default defineConfig(({ mode }) => {
  const backend = mode === "e2e" ? "127.0.0.1:8512" : "127.0.0.1:8000";
  return {
    plugins: [react(), tailwindcss()],
    server: {
      host: true,
      port: 5173,
      proxy: {
        "/api": { target: `http://${backend}`, changeOrigin: true },
        "/media": { target: `http://${backend}`, changeOrigin: true },
        "/ws": { target: `ws://${backend}`, ws: true },
      },
    },
  };
});
