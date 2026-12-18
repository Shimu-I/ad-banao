#!/usr/bin/env bash
# SonarQube analysis on the local server (compose.sonar.yml).
#   sh scripts/sonar.sh token   first time: set the admin password and create an analysis token, both written to .env
#   sh scripts/sonar.sh         coverage reports (backend XML, web lcov) + scan; then open http://localhost:9000
#                               and reports/index.html (its SonarQube section comes from reports/sonar/summary.json)
# Secrets are only written to .env (git-ignored) and never printed.
set -eu
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT"
PY="${PY:-$ROOT/venv/bin/python}"
HOST="${SONAR_HOST_URL:-http://localhost:${SONAR_PORT:-9000}}"

env_value() { grep -E "^$1=" .env 2>/dev/null | tail -1 | cut -d= -f2- || true; }
set_env() {  # replace or add KEY=value in .env without echoing the value
  touch .env
  grep -vE "^$1=" .env > .env.sonar.tmp || true
  printf '%s=%s\n' "$1" "$2" >> .env.sonar.tmp
  mv .env.sonar.tmp .env
}
wait_up() {
  printf 'waiting for SonarQube at %s ' "$HOST"
  for _ in $(seq 1 90); do
    if curl -fs "$HOST/api/system/status" | grep -q '"status":"UP"'; then echo up; return 0; fi
    printf '.'; sleep 5
  done
  echo; echo "SonarQube is not up: docker compose -f compose.sonar.yml logs sonarqube" >&2; exit 1
}

if [ "${1:-}" = "token" ]; then
  wait_up
  password="$(env_value SONAR_ADMIN_PASSWORD)"
  if curl -fs -u admin:admin "$HOST/api/authentication/validate" | grep -q '"valid":true'; then
    password="$("$PY" -c 'import secrets; print("Sq-" + secrets.token_urlsafe(18))')"
    curl -fs -u admin:admin -X POST "$HOST/api/users/change_password" \
      --data-urlencode login=admin --data-urlencode previousPassword=admin --data-urlencode "password=$password"
    set_env SONAR_ADMIN_PASSWORD "$password"
    echo "admin password changed; saved as SONAR_ADMIN_PASSWORD in .env (log in at $HOST as admin)"
  fi
  [ -n "$password" ] || { echo "admin password unknown: set SONAR_ADMIN_PASSWORD in .env" >&2; exit 1; }
  name="adbanao-$(date +%Y%m%d%H%M%S)"
  token="$(curl -fs -u "admin:$password" -X POST "$HOST/api/user_tokens/generate" --data-urlencode "name=$name" \
    | "$PY" -c 'import json, sys; print(json.load(sys.stdin)["token"])')"
  set_env SONAR_TOKEN "$token"
  echo "analysis token saved as SONAR_TOKEN in .env"
  exit 0
fi

TOKEN="${SONAR_TOKEN:-$(env_value SONAR_TOKEN)}"
[ -n "$TOKEN" ] || { echo "no SONAR_TOKEN: run sh scripts/sonar.sh token" >&2; exit 1; }
mkdir -p reports/junit reports/web-coverage

echo "== backend tests with coverage (reports/coverage.xml)"
"$PY" -m pytest -q -p no:cacheprovider backend/tests -m "not fuzz" --cov --cov-report=xml:reports/coverage.xml \
  --junitxml=reports/junit/sonar-backend.xml || echo "backend tests had failures; the scan still runs and shows them"

echo "== web tests with coverage (reports/web-coverage/lcov.info)"
# The vite config measures only src/features and src/shared for the 80% gate; for the dashboard, measure all of src.
sh scripts/web_linux.sh npx vitest run --coverage --coverage.include='src/**' \
  --coverage.exclude='src/**/*.test.*' --coverage.exclude='src/test/**' \
  --coverage.reporter=lcov --coverage.reporter=text-summary \
  --coverage.thresholds.statements=0 --coverage.thresholds.branches=0 \
  --coverage.thresholds.functions=0 --coverage.thresholds.lines=0 || echo "web tests had failures"
# lcov paths point into the Linux copy; make them relative to the repository so Sonar finds the files.
COPY="${ADBANAO_WEB_LINUX:-$HOME/.cache/adbanao-web-linux}/web"
if [ -f reports/web-coverage/lcov.info ]; then
  sed -i "s#^SF:$COPY/#SF:web/#; s#^SF:src/#SF:web/src/#" reports/web-coverage/lcov.info
fi

echo "== scan"
# Same path inside the container as outside, so the absolute paths in coverage.xml resolve.
docker run --rm --network host --user "$(id -u):$(id -g)" \
  -e SONAR_HOST_URL="$HOST" -e SONAR_TOKEN="$TOKEN" -e SONAR_USER_HOME="$ROOT/.scannerwork/home" \
  -v "$ROOT:$ROOT" -w "$ROOT" sonarsource/sonar-scanner-cli -Dsonar.qualitygate.wait=true \
  || echo "scan finished; the Quality Gate did not pass (see the dashboard)"
SONAR_HOST_URL="$HOST" SONAR_TOKEN="$TOKEN" "$PY" scripts/sonar_report.py || echo "report page not updated"
echo "dashboard: $HOST/dashboard?id=adbanao"
