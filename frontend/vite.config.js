import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// In dev, requests to /api are proxied to the Django server so you don't
// fight CORS locally. In production set VITE_API_BASE to the deployed backend.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://localhost:8000",
        changeOrigin: true,
      },
    },
  },
});
