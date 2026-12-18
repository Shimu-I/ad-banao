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
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    css: false,
    // Coverage gate (P1-05): the target structure must stay at 80% or more. Pages still outside features/ and
    // shared/ are not measured until they move there in P4.
    coverage: {
      provider: "v8",
      include: ["src/features/**", "src/shared/**"],
      exclude: ["src/legacy/**"], // TODO(P4-12): remove with the legacy pages
      thresholds: { statements: 80, branches: 80, functions: 80, lines: 80 },
      reportsDirectory: "../reports/web-coverage",
    },
  },
});
