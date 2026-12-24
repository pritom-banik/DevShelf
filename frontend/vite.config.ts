import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";
import tailwindcss from "@tailwindcss/vite";

// During `npm run dev`, API calls go to the running DevShelf backend.
export default defineConfig({
  plugins: [react(), tailwindcss()],
  server: { proxy: { "/api": { target: "http://127.0.0.1:8765", changeOrigin: true } } },
  build: { outDir: "dist", emptyOutDir: true },
});
