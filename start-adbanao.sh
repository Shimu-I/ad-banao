#!/usr/bin/env bash
# One command to run AdBanao: frees busy ports, checks the database, migrates, fixes the admin,
# then starts the API, which also serves the app. Press Ctrl+C to stop everything.
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
ROOT="$PWD"; PY="$ROOT/.venv/bin/python"; HOST=127.0.0.1
[ -x "$PY" ] || PY="$ROOT/venv/bin/python"  # the Linux name when .venv belongs to Windows
[ -x "$PY" ] || { echo "Run ./apply-fix.sh first."; exit 1; }
mkdir -p .run-logs

free_port() { "$PY" scripts/free_port.py "$@"; local rc=$?; sleep 1; return $rc; }
db_ok() { (cd backend && "$PY" -c "from app.core.config import get_settings; from app.db.session import make_engine; make_engine(get_settings().database.url).connect().close()" >/dev/null 2>&1); }

free_port 8000 || exit 1

build_web() {
  [[ -f web/dist/index.html ]] && return 0
  command -v npm >/dev/null || { echo "ERROR: the app needs Node.js (npm) to be built once. Install Node.js 20 or newer from nodejs.org, then run this again."; return 1; }
  echo "Building the app (first time only, about a minute)..."
  (cd web && npm ci --ignore-scripts --no-audit --no-fund >/dev/null && npm run build >/dev/null) || { echo "ERROR: the app build failed. Run 'cd web && npm ci && npm run build' to see why."; return 1; }
}
build_web || exit 1

if ! db_ok; then
  if grep -q '^DATABASE_URL=postgres' .env; then
    command -v docker >/dev/null || { echo "ERROR: PostgreSQL needs Docker, and Docker is not installed or not on the PATH. Install it, or use the no-Docker quick start: ./apply-fix.sh --sqlite"; exit 1; }
    echo "Starting the PostgreSQL container..."
    docker compose up -d db || { echo "ERROR: Docker could not start the database. Is Docker running? (Docker Desktop on Windows and Mac, 'sudo systemctl start docker' on Linux)"; exit 1; }
    for _ in $(seq 1 60); do db_ok && break; sleep 1; done
  fi
  db_ok || { echo "ERROR: cannot reach the database. Check the DATABASE_URL line in .env, or use the no-Docker quick start: ./apply-fix.sh --sqlite"; exit 1; }
fi

(cd backend && "$PY" -m alembic upgrade head >/dev/null) || { echo "ERROR: migration failed."; exit 1; }
"$PY" scripts/setup_admin.py || exit 1

(cd backend && exec "$PY" -m uvicorn app.main:app --host $HOST --port 8000 --reload >"$ROOT/.run-logs/api.log" 2>&1) &
API=$!
stop_api() {  # let the server close by itself first: a half-closed one looks like another program on the port
  kill $API 2>/dev/null
  for _ in $(seq 1 20); do kill -0 $API 2>/dev/null || break; sleep 0.5; done
  free_port 8000
}
trap 'stop_api; echo Stopped.; exit 0' INT TERM HUP

for _ in $(seq 1 30); do curl -fs "http://$HOST:8000/health" >/dev/null 2>&1 && break; sleep 1; done
curl -fs "http://$HOST:8000/health" >/dev/null 2>&1 || { echo "API did not start. See .run-logs/api.log"; kill $API 2>/dev/null; exit 1; }
cat <<MSG

AdBanao is running. Use ONLY these links (127.0.0.1, typed or clicked here):
  App:    http://$HOST:8000/
  Admin:  http://$HOST:8000/admin-login
  Email:  $("$PY" -c "import sys;sys.path.insert(0,'scripts');import _admin_creds as c;print(c.load()[0])")
  Password and secret word: in .env (ADBANAO_ADMIN_PASSWORD, ADBANAO_ADMIN_SECRET)
Logs: .run-logs/api.log      Stop: Ctrl+C
MSG
if [ -n "${ADBANAO_OPEN_BROWSER:-}" ] && command -v xdg-open >/dev/null; then xdg-open "http://$HOST:8000/" >/dev/null 2>&1 & fi
wait
