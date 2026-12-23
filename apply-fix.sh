#!/usr/bin/env bash
# Run once from the project folder:  ./apply-fix.sh        (or --sqlite for the optional no-Docker quick start, --postgres to switch to PostgreSQL)
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
[ -f Makefile ] && [ -d backend ] || { echo "Run this inside the adbanao project folder."; exit 1; }
chmod +x start-adbanao.sh stop-adbanao.sh
if [ ! -x .venv/bin/python ]; then
  echo "Creating the virtual environment..."; python3 -m venv .venv || exit 1
fi
.venv/bin/python -m pip install -q -r backend/requirements.txt || exit 1
.venv/bin/python scripts/fix_env.py "$@" || exit 1
if [[ ! -f web/dist/index.html ]]; then
  if command -v npm >/dev/null; then
    echo "Building the app..."; (cd web && npm ci --ignore-scripts --no-audit --no-fund >/dev/null && npm run build >/dev/null) || { echo "The app build failed. Run 'cd web && npm ci && npm run build' to see why."; exit 1; }
  else
    echo "NOTE: Node.js is not installed, so the app is not built yet. Install Node.js 20+ (nodejs.org) and run this again."
  fi
fi
grep -q '^start:' Makefile || printf '\nstart:  ## One command: fix ports, migrate, set admin, run everything\n\t./start-adbanao.sh\n\nstop:  ## Free port 8000\n\t./stop-adbanao.sh\n' >> Makefile
echo; echo "Done. Now run:  ./start-adbanao.sh"
