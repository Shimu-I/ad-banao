import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { Buffer } from "node:buffer";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { fileURLToPath, URL } from "node:url";
import { gunzipSync, gzipSync } from "node:zlib";
import type { Plugin } from "vite";
import { defineConfig } from "vitest/config";

// "Remove background" is part of the site since P5-16. Build with VITE_FEATURE_CUTOUT=false to leave it out.
if (!process.env.VITEST) process.env.VITE_FEATURE_CUTOUT ??= "true";

const fromPackage = (path: string) => readFileSync(new URL(`./node_modules/${path}`, import.meta.url));
const language = (name: string) =>
  gunzipSync(fromPackage(`@tesseract.js-data/${name}/4.0.0_best_int/${name}.traineddata.gz`));

/**
 * The files of the reader (src/features/ads/readPicture.ts) under their own names, which it asks for, in a folder whose
 * name changes with them: browsers keep everything under assets/ for a year.
 */
function readBackFiles(): Plugin {
  const files: Record<string, Buffer> = {
    "worker.min.js": fromPackage("tesseract.js/dist/worker.min.js"),
    "tesseract-core-simd-lstm.js": fromPackage("tesseract.js-core/tesseract-core-simd-lstm.js"),
    "tesseract-core-simd-lstm.wasm": fromPackage("tesseract.js-core/tesseract-core-simd-lstm.wasm"),
    "eng.traineddata": language("eng"),
    "ben.traineddata": language("ben"),
  };
  const all = createHash("sha256");
  for (const file of Object.values(files)) all.update(file);
  const folder = `assets/reader-${all.digest("hex").slice(0, 8)}/`;
  process.env.VITE_READ_BACK_FILES = `/${folder}`;
  return {
    name: "read-back-files",
    buildStart() {
      if (this.environment.mode !== "build") return;
      for (const [name, source] of Object.entries(files))
        this.emitFile({ type: "asset", fileName: folder + name, source });
    },
    configureServer(server) {
      server.middlewares.use((request, response, next) => {
        const name = request.url?.startsWith(`/${folder}`) ? request.url.slice(folder.length + 1) : "";
        if (!Object.hasOwn(files, name)) {
          next();
          return;
        }
        const kind = name.endsWith(".js") ? "text/javascript" : name.endsWith(".wasm") ? "application/wasm" : "";
        response.setHeader("Content-Type", kind || "application/octet-stream");
        response.end(files[name]);
      });
    },
  };
}

/** Puts a compressed copy next to the runtimes, the model and the language files: the small server should not do it per download. */
const compressedCopies: Plugin = {
  name: "compressed-copies",
  apply: "build",
  generateBundle(_options, bundle) {
    for (const [fileName, file] of Object.entries(bundle))
      if (file.type === "asset" && /\.(wasm|onnx|traineddata)$/.test(fileName))
        this.emitFile({
          type: "asset",
          fileName: `${fileName}.gz`,
          source: gzipSync(Buffer.from(file.source), { level: 9 }),
        });
  },
};

export default defineConfig({
  plugins: [react(), tailwindcss(), ...(process.env.VITEST ? [] : [readBackFiles()]), compressedCopies],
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
