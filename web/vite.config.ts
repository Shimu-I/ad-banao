import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { fileURLToPath, URL } from "node:url";
import { defineConfig } from "vitest/config";

// The app is served by the API under /next/ while the old pages still live at /. When the last page has moved,
// base becomes "/" and the old frontend/ folder is deleted.
export default defineConfig({
  base: "/next/",
  plugins: [react(), tailwindcss()],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: {
    port: 5174,
    // Same address for page and API, as online: the sign-in cookie just works and there is no CORS.
    proxy: { "/api": "http://localhost:8000", "/health": "http://localhost:8000" },
  },
  test: { environment: "jsdom", setupFiles: ["./src/test/setup.ts"], css: false },
});
