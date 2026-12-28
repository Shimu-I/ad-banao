/**
 * No page writes HTML strings into the document (LINT-WEB-011): the lint rule refuses them, and no file uses them. The
 * names are put together here, so that a search of src for them finds real uses only.
 */
import { ESLint } from "eslint";
import { readdirSync, readFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join } from "node:path";
import { describe, expect, it } from "vitest";

const require = createRequire(import.meta.url);
const web = dirname(require.resolve("../../package.json"));
const LINT_TIMEOUT_MS = 60_000;

const NAMES = ["inner", "outer", "insertAdjacent", "dangerouslySetInner"].map((start) => `${start}HTML`);
const [INNER, OUTER, INSERT, REACT_PROP] = NAMES;

describe("HTML strings", () => {
  it(
    "[LINT-WEB-011] the lint rules refuse every way to write one",
    async () => {
      const eslint = new ESLint({ cwd: web });
      const brokenRules = async (code: string) => {
        const [result] = await eslint.lintText(code, { filePath: join(web, "src/app/AppFrame.tsx") });
        return result.messages.map((message) => message.ruleId);
      };
      expect(await brokenRules(`document.body.${INNER} = "x";`)).toContain("no-restricted-properties");
      expect(await brokenRules(`document.body.${OUTER} = "x";`)).toContain("no-restricted-properties");
      expect(await brokenRules(`document.body.${INSERT}("beforeend", "x");`)).toContain("no-restricted-properties");
      expect(await brokenRules(`export const X = () => <p ${REACT_PROP}={{ __html: "x" }} />;`)).toContain(
        "no-restricted-syntax",
      );
    },
    LINT_TIMEOUT_MS,
  );

  it("[LINT-WEB-011] no source file uses one", () => {
    const src = join(web, "src");
    const files = readdirSync(src, { recursive: true, encoding: "utf-8" }).filter((file) => /\.tsx?$/.test(file));
    expect(files.length).toBeGreaterThan(100);
    const unsafe = new RegExp(NAMES.join("|"));
    expect(files.filter((file) => unsafe.test(readFileSync(join(src, file), "utf-8")))).toEqual([]);
  });
});
