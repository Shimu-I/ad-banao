/**
 * Static gates for the web app, run with the same node_modules as the unit tests (LINT-WEB-008..010 and LINT-API-015 in
 * docs/testing/lint-static.md). They call the tools the npm scripts call, so `npm test` fails when
 * `npm run typecheck`, `npm run lint` or `npm run format:check` would.
 */
import { spawnSync } from "node:child_process";
import { mkdtempSync, readFileSync, rmSync } from "node:fs";
import { createRequire } from "node:module";
import { tmpdir } from "node:os";
import { dirname, join } from "node:path";
import { format, resolveConfig } from "prettier";
import { describe, expect, it } from "vitest";

const require = createRequire(import.meta.url);
const web = join(dirname(require.resolve("../../package.json")));
const TOOL_TIMEOUT_MS = 180_000;

/** Run a package's bin script with the current Node and return its exit code and output. */
function run(script: string, args: string[]): { status: number | null; output: string } {
  const result = spawnSync(process.execPath, [join(web, "node_modules", script), ...args], {
    cwd: web,
    encoding: "utf-8",
    timeout: TOOL_TIMEOUT_MS,
  });
  return { status: result.status, output: `${result.stdout}${result.stderr}`.slice(-4000) };
}

describe("web static checks", () => {
  it(
    "[LINT-API-015] the generated API types match the reviewed OpenAPI document (npm run gen:api)",
    async () => {
      const folder = mkdtempSync(join(tmpdir(), "adbanao-api-"));
      try {
        const output = join(folder, "schema.d.ts");
        const document = join(web, "../tests/contract/openapi.json");
        const result = run("openapi-typescript/bin/cli.js", [document, "--output", output]);
        expect(result.status, result.output).toBe(0);
        const committed = join(web, "src/shared/api/schema.d.ts");
        const options = { ...(await resolveConfig(committed, { editorconfig: true })), filepath: committed };
        const fresh = await format(readFileSync(output, "utf-8"), options);
        // Compared as a yes or no: a diff of 6,000 lines helps nobody.
        expect(fresh === readFileSync(committed, "utf-8"), "schema.d.ts is stale: run npm run gen:api").toBe(true);
      } finally {
        rmSync(folder, { recursive: true, force: true });
      }
    },
    TOOL_TIMEOUT_MS,
  );

  it(
    "[LINT-WEB-008] the TypeScript type check has no errors",
    () => {
      const { status, output } = run("@typescript/native/bin/tsc", ["--noEmit", "-p", "."]);
      expect(status, output).toBe(0);
    },
    TOOL_TIMEOUT_MS,
  );

  it(
    "[LINT-WEB-009] the linter reports no errors and no warnings",
    () => {
      const { status, output } = run("oxlint/bin/oxlint", ["--deny-warnings", "src"]);
      expect(status, output).toBe(0);
    },
    TOOL_TIMEOUT_MS,
  );

  it(
    "[LINT-WEB-009] ESLint reports no errors and no warnings",
    () => {
      const { status, output } = run("eslint/bin/eslint.js", ["--max-warnings", "0", "src"]);
      expect(status, output).toBe(0);
    },
    TOOL_TIMEOUT_MS,
  );

  it(
    "[LINT-WEB-010] every source file is formatted by Prettier",
    () => {
      const { status, output } = run("prettier/bin/prettier.cjs", ["--check", "src"]);
      expect(status, output).toBe(0);
    },
    TOOL_TIMEOUT_MS,
  );
});
