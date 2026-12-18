#!/usr/bin/env sh
# Compile the backend lock files (P1-06). Run it in the folder that holds requirements*.in and requirements*.txt:
#   cd backend && sh ../scripts/compile_locks.sh        (make lock does this)
# Existing pins in the .txt files are kept; only new needs are resolved. The command is written into each file's
# header exactly as below, and Renovate's pip-compile manager reruns it from that header, so keep the `--opt=value`
# form and the plain file names (Renovate rejects `-o`, `--no-header` and options without `=`).
set -eu
UV="${UV:-uv}"
for name in requirements requirements-dev; do
  "$UV" pip compile "$name.in" --universal --generate-hashes --python-version=3.12 "--output-file=$name.txt" --quiet
done
