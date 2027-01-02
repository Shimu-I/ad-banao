import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { Buffer } from "node:buffer";
import { fileURLToPath, URL } from "node:url";
import { gzipSync } from "node:zlib";
import type { Plugin } from "vite";
import { defineConfig } from "vitest/config";

// "Remove background" is part of the site since P5-16. Build with VITE_FEATURE_CUTOUT=false to leave it out.
if (!process.env.VITEST) process.env.VITE_FEATURE_CUTOUT ??= "true";

/** Puts a compressed copy next to the runtime and the model of the cutout: the small server should not do it per download. */
const compressedCopies: Plugin = {
  name: "compressed-copies",
  apply: "build",
  generateBundle(_options, bundle) {
    for (const [fileName, file] of Object.entries(bundle))
      if (file.type === "asset" && /\.(wasm|onnx)$/.test(fileName))
        this.emitFile({
          type: "asset",
          fileName: `${fileName}.gz`,
          source: gzipSync(Buffer.from(file.source), { level: 9 }),
        });
  },
};

export default defineConfig({
  plugins: [react(), tailwindcss(), compressedCopies],
  resolve: { alias: { "@": fileURLToPath(new URL("./src", import.meta.url)) } },
  server: {
    port: 5174,
    // Same address for page and API, as online: the sign-in cookie just works and there is no CORS.
    proxy: { "/api": "http://localhost:8000", "/health": "http://localhost:8000" },
  },
  test: {
    environment: "jsdom",
    setupFiles: ["./src/test/setup.ts"],
    // Styles are not applied in tests, but a test that asks for the text of a stylesheet (?raw) gets it.
    css: { include: [/\.css\?raw$/] },
    // Coverage gate (P1-05).
    coverage: {
      provider: "v8",
      include: ["src/features/**", "src/shared/**"],
      thresholds: { statements: 80, branches: 80, functions: 80, lines: 80 },
      reportsDirectory: "../reports/web-coverage",
    },
  },
});
