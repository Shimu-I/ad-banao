# ADR 0038: The web app is split into app, features and shared, and ESLint checks the borders

Status: proposed (2026-12-27, agent, task P4-01). Becomes accepted when the owner merges the pull request. The packages and the scope of the
strict rules were approved by the owner on 2026-12-27.

## Context
ADR 0009 says that web features never import each other's internals, but nothing checked it. The pages are large files that P4-04 to P4-12
rewrite one by one, so old and new code live side by side for a while. typescript-eslint needs the TypeScript 6 API; the app uses TypeScript 7.

## Decision
- `src/app` holds the router, providers, error boundary and layout; `src/features/<name>` one part of the product; `src/shared` what all use.
- Each feature lists its pages in `routes/` and offers them through `index.ts`. The router only puts the lists together. Until a feature is
  rewritten, its routes load the old page, so the change of a page stays inside its feature.
- `eslint.config.js` runs typescript-eslint strict-type-checked, react-hooks, jsx-a11y (strict) and the import borders on everything except
  the folders in `OLD_CODE`. Those keep oxlint. A test fails when a folder is added to that list.
- ESLint reads types with TypeScript 6 (`typescript` is an alias of Microsoft's `@typescript/typescript6`). `tsc` stays TypeScript 7
  (`@typescript/native`).

## Alternatives
- Strict rules on all code now: about 860 findings, most of them in pages that are about to be replaced.
- ESLint 9: no override for jsx-a11y, but it is no longer supported.
- oxlint alone: it has neither all strict type-aware rules nor the import borders the catalogue asks for (LINT-WEB-009).
- Moving the old pages into the features first: they would fail the strict rules and the 80% coverage gate.

## Consequences
- The coverage gate on `features/` and `shared/` measures real code for the first time.
- Two TypeScript versions are installed (24 MB more, development only). Drop the alias when typescript-eslint supports TypeScript 7.
- jsx-a11y does not name ESLint 10 yet, so `package.json` overrides its peer version. Drop the override when it does.
- Features may import old folders until P4-12 removes that policy together with the folders.
