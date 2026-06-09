import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// `base` is set via env so dev stays at "/" and the GitHub Pages build
// gets "/efx-market-making-analytics/" (set in .github/workflows/deploy.yml).
const base = process.env.VITE_BASE_PATH ?? "/";

export default defineConfig({
  base,
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": {
        target: "http://127.0.0.1:8000",
        changeOrigin: true,
        rewrite: (p) => p.replace(/^\/api/, ""),
      },
    },
  },
});
