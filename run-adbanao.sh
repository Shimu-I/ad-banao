#!/usr/bin/env bash
# Double-click this file to run AdBanao on Linux: it opens a terminal window if there is none, starts Docker when the
# database needs it, runs start-adbanao.sh and opens the app in the browser. Close the window or press Ctrl+C to stop.
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
SELF="$PWD/run-adbanao.sh"

if [ ! -t 1 ] && [ -z "${ADBANAO_IN_WINDOW:-}" ]; then  # started by a double click
  export ADBANAO_IN_WINDOW=1
  command -v konsole >/dev/null && exec konsole -e "$SELF"
  command -v gnome-terminal >/dev/null && exec gnome-terminal -- "$SELF"
  for window in kitty alacritty xterm; do
    command -v "$window" >/dev/null || continue
    [ "$window" = kitty ] && exec kitty "$SELF"
    exec "$window" -e "$SELF"
  done
  echo "No terminal program found. Run ./run-adbanao.sh in a terminal."; exit 1
fi

finish() {  # keep the window open, so that the last message can be read
  [ -t 0 ] && read -r -p "Press Enter to close this window. " _
  exit "$1"
}

database_answers() {  # the host and port of DATABASE_URL accept a connection
  local address host port
  address="$(sed -nE 's#^DATABASE_URL=postgres[^:]*://([^@/]*@)?([^/?[:space:]]+).*#\2#p' .env | tail -n 1)"
  host="${address%%:*}"; port="${address##*:}"; [ "$port" = "$address" ] && port=5432
  timeout 3 bash -c 'exec 3<>"/dev/tcp/$0/$1"' "$host" "$port" 2>/dev/null
}

[ -f .env ] || { echo "ERROR: there is no .env file. Run ./apply-fix.sh first."; finish 1; }

if grep -q '^DATABASE_URL=postgres' .env && ! database_answers && command -v docker >/dev/null && ! docker info >/dev/null 2>&1; then
  echo "Starting Docker for the database (your computer may ask for your password)..."
  systemctl start docker || { echo "ERROR: Docker did not start. Try: sudo systemctl start docker"; finish 1; }
  for _ in $(seq 1 30); do docker info >/dev/null 2>&1 && break; sleep 1; done
fi

trap : INT  # Ctrl+C stops the app; this script then still says goodbye
ADBANAO_OPEN_BROWSER=1 ./start-adbanao.sh
finish $?
