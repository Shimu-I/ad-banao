/**
 * ESLint for the new structure (P4-01): the strict type-aware rules, React hooks, accessibility and the import
 * boundaries of CLAUDE.md. oxlint still checks every file, the old ones included (`npm run lint` runs both).
 */
import { defineConfig, globalIgnores } from "eslint/config";
import boundaries from "eslint-plugin-boundaries";
import jsxA11y from "eslint-plugin-jsx-a11y";
import reactHooks from "eslint-plugin-react-hooks";
import tseslint from "typescript-eslint";

/**
 * The old folders, left to oxlint until the task named here rewrites them. The list may only get
 * shorter: src/test/import-rules.test.ts fails when a folder is added.
 */
const OLD_CODE = [
  "src/components", // TODO(P4-12): split over features/ and shared/ui
  "src/legacy", // TODO(P4-12): delete
  "src/lib", // TODO(P4-04): auth, email gate and backup move to features/auth and features/profile
  "src/pages", // TODO(P4-12): each page is replaced by its feature (P4-04 to P4-10)
];

const HTML_STRINGS = "HTML strings are not allowed: render React elements.";

/** An import policy: files of `from` may import any file of `to`. */
const allow = (from, ...to) => ({ from: { element: { type: from } }, allow: { to: { element: { type: to } } } });

export default defineConfig([
  globalIgnores([...OLD_CODE.map((folder) => `${folder}/**`), "dist/**", "coverage/**"]),
  {
    files: ["src/**/*.{ts,tsx}"],
    extends: [tseslint.configs.strictTypeChecked, jsxA11y.flatConfigs.strict, reactHooks.configs.flat.recommended],
    plugins: { boundaries },
    languageOptions: { parserOptions: { projectService: true, tsconfigRootDir: import.meta.dirname } },
    linterOptions: { reportUnusedDisableDirectives: "error" },
    settings: {
      "import/resolver": { typescript: { project: "./tsconfig.json" } },
      "boundaries/elements": [
        { type: "test", pattern: "src/test" },
        { type: "app", pattern: "src/app" },
        { type: "feature", pattern: "src/features/*", capture: ["feature"] },
        { type: "shared", pattern: "src/shared" },
        { type: "old", pattern: OLD_CODE },
      ],
    },
    rules: {
      "boundaries/dependencies": [
        "error",
        {
          default: "disallow",
          message: "{{from.element.type}} may not import {{to.element.type}} here (docs/06-frontend.md, Import rules).",
          policies: [
            allow("test", "shared"),
            allow("app", "app", "shared"),
            allow("feature", "shared"),
            allow("feature", "old"), // TODO(P4-12): remove with the old pages
            allow("shared", "shared"),
            // A feature is open to itself; to everyone else only its index.ts is.
            {
              from: { element: { type: "feature" } },
              allow: { to: { element: { type: "feature", captured: { feature: "{{from.element.captured.feature}}" } } } },
            },
            {
              from: { element: { type: ["app", "feature"] } },
              allow: { to: { element: { type: "feature", internalPath: "index.ts" } } },
            },
          ],
        },
      ],
      "no-restricted-properties": [
        "error",
        ...["innerHTML", "outerHTML", "insertAdjacentHTML"].map((property) => ({ property, message: HTML_STRINGS })),
      ],
      "no-restricted-syntax": [
        "error",
        { selector: "JSXAttribute[name.name='dangerouslySetInnerHTML']", message: HTML_STRINGS },
      ],
    },
  },
  {
    files: ["src/app/**/*.{ts,tsx}", "src/features/**/*.{ts,tsx}"],
    rules: {
      "no-restricted-globals": ["error", { name: "fetch", message: "Call the API through src/shared/api." }],
    },
  },
  {
    files: ["src/**/*.test.{ts,tsx}"],
    rules: {
      "@typescript-eslint/require-await": "off", // a fake keeps the async shape of what it stands in for
      "@typescript-eslint/unbound-method": "off", // tests compare and restore functions such as window.fetch
    },
  },
]);
