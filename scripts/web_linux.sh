#!/usr/bin/env bash
# Run web commands on Linux when web/node_modules was installed on Windows (its .bin shims call node.exe and its
# native packages are Windows builds). Mirrors web/ without node_modules into a copy outside the repository
# (default ~/.cache/adbanao-web-linux/web; outside, because oxlint skips git-ignored folders), installs Linux packages
# there once (again when package-lock.json changes), then runs the command in that copy. A `reports` link next to the
# copy points at the repository's reports/ (coverage lands in reports/web-coverage) and a `tests` link at tests/ (Newman).
# `sh scripts/web_linux.sh build` also copies the built dist/ back to web/dist, which the API serves under /next/;
# `sh scripts/web_linux.sh format` runs Prettier and copies the formatted src/ back to web/src.
# `sh scripts/web_linux.sh gen:api` writes the API types from tests/contract/openapi.json to web/src/shared/api/schema.d.ts.
# web/node_modules is never touched, so the Windows setup keeps working.
#   sh scripts/web_linux.sh npx vitest run --coverage
#   sh scripts/web_linux.sh     (sync and install only; then: venv/bin/python scripts/verify.py fast --web ~/.cache/adbanao-web-linux/web)
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BASE="${ADBANAO_WEB_LINUX:-$HOME/.cache/adbanao-web-linux}"
COPY="$BASE/web"
mkdir -p "$COPY"
ln -sfn "$ROOT/reports" "$BASE/reports"
ln -sfn "$ROOT/tests" "$BASE/tests"  # Newman runs ../tests/postman from the web folder
# --delete keeps the copy identical to web/; excluded folders are neither copied nor deleted.
rsync -a --delete --exclude node_modules --exclude dist --exclude coverage "$ROOT/web/" "$COPY/"
STAMP="$COPY/node_modules/.installed-lock"
if [ ! -f "$STAMP" ] || ! cmp -s "$COPY/package-lock.json" "$STAMP"; then
  (cd "$COPY" && npm ci --no-audit --no-fund)
  cp "$COPY/package-lock.json" "$STAMP"
fi
cd "$COPY"
if [ "${1:-}" = "build" ]; then
  npm run build
  rsync -a --delete "$COPY/dist/" "$ROOT/web/dist/"
  exit 0
fi
if [ "${1:-}" = "format" ]; then
  npx --no-install prettier --write src
  rsync -a "$COPY/src/" "$ROOT/web/src/"  # no --delete: formatting only rewrites files, it never removes one
  exit 0
fi
if [ "${1:-}" = "gen:api" ]; then
  npm run gen:api
  cp "$COPY/src/shared/api/schema.d.ts" "$ROOT/web/src/shared/api/schema.d.ts"
  exit 0
fi
if [ "$#" -gt 0 ]; then exec "$@"; fi
