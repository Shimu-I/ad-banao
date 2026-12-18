#!/bin/sh
# Fails when a backend/requirements*.txt is not the compiled form of its .in file (make lock-check; CI lock job).
# Compiles copies in reports/lock/ with the same command as `make lock` (scripts/compile_locks.sh), keeping existing
# pins, so the compiled files can be taken from there (CI uploads that folder) when the check fails.
set -eu
root="$(cd "$(dirname "$0")/.." && pwd)"
out="$root/reports/lock"
mkdir -p "$out"  # every file in it is overwritten below, so nothing needs clearing first
cp "$root"/backend/requirements*.in "$out/"
for name in requirements requirements-dev; do
  if grep -q -- '--hash=' "$root/backend/$name.txt" 2>/dev/null; then cp "$root/backend/$name.txt" "$out/$name.txt"; fi
done
# Compiled in the copy folder so the header (which Renovate reads) names the plain file names.
(cd "$out" && sh "$root/scripts/compile_locks.sh")
status=0
for name in requirements requirements-dev; do
  if ! diff -u "$root/backend/$name.txt" "$out/$name.txt"; then
    echo "backend/$name.txt is not the compiled form of $name.in: run make lock (or take reports/lock/$name.txt)."
    status=1
  fi
done
exit "$status"
