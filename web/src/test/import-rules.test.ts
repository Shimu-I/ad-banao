/**
 * The import rules of docs/06-frontend.md, tried on small examples with the real eslint.config.js (LINT-WEB-009): a
 * boundary that quietly stopped matching would otherwise look the same as clean code.
 */
import { ESLint } from "eslint";
import { readdirSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { describe, expect, it } from "vitest";

const require = createRequire(import.meta.url);
const web = dirname(require.resolve("../../package.json"));
const eslint = new ESLint({ cwd: web });
const LINT_TIMEOUT_MS = 60_000;

/** The rules that `code` breaks when it stands in `file` (an existing file, whose text is not read). */
async function brokenRules(file: string, code: string): Promise<(string | null)[]> {
  const [result] = await eslint.lintText(code, { filePath: join(web, "src", file) });
  return result.messages.map((message) => message.ruleId);
}

const BOUNDARY = "boundaries/dependencies";

describe("import rules", () => {
  it.each([
    ["a feature", "features/home/index.ts", "@/features/admin/routes"],
    ["the app", "app/router.tsx", "@/features/admin/routes"],
  ])(
    "[LINT-WEB-009] %s cannot import the inside of another feature",
    async (_who, file, target) => {
      expect(await brokenRules(file, `import "${target}";`)).toContain(BOUNDARY);
    },
    LINT_TIMEOUT_MS,
  );

  it.each([
    ["shared code", "a feature", "shared/lib/nav.ts", "@/features/admin"],
    ["shared code", "the app", "shared/lib/nav.ts", "@/app/router"],
    ["shared code", "an old page", "shared/lib/nav.ts", "@/pages/Dashboard"],
    ["a feature", "the app", "features/home/index.ts", "@/app/router"],
    ["the app", "an old page", "app/router.tsx", "@/pages/Dashboard"],
  ])(
    "[LINT-WEB-009] %s cannot import %s",
    async (_from, _to, file, target) => {
      expect(await brokenRules(file, `import "${target}";`)).toContain(BOUNDARY);
    },
    LINT_TIMEOUT_MS,
  );

  it.each([
    ["another feature's index.ts", "features/home/index.ts", "@/features/admin"],
    ["its own files", "features/home/index.ts", "@/features/home/routes"],
    ["shared code", "features/home/index.ts", "@/shared/lib/nav"],
  ])(
    "[LINT-WEB-009] a feature can import %s",
    async (_what, file, target) => {
      expect(await brokenRules(file, `import "${target}";`)).not.toContain(BOUNDARY);
    },
    LINT_TIMEOUT_MS,
  );

  it(
    "[LINT-WEB-009] a feature calls the API through shared/api, not with fetch",
    async () => {
      expect(await brokenRules("features/home/index.ts", 'void fetch("/api/v1/brands");')).toContain(
        "no-restricted-globals",
      );
    },
    LINT_TIMEOUT_MS,
  );

  it("[LINT-WEB-009] only the old folders are left out, and no new one joins them", async () => {
    const folders = readdirSync(join(web, "src"), { withFileTypes: true }).filter((entry) => entry.isDirectory());
    const skipped: string[] = [];
    for (const { name } of folders) {
      if (await eslint.isPathIgnored(join(web, "src", name, "example.ts"))) skipped.push(name);
    }
    expect(["components", "legacy", "lib", "pages"]).toEqual(expect.arrayContaining(skipped));
  });
});
