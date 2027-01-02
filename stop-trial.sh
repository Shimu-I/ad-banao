#!/usr/bin/env bash
# Stops AdBanao. Double-click it on Linux (a desktop message says how it went) or run it in a terminal.
# The database keeps running: it holds the data and is quicker to start next time.
cd "$(dirname "${BASH_SOURCE[0]}")" || exit 1
PY=.venv/bin/python; [ -x "$PY" ] || PY=venv/bin/python
stop_app() { "$PY" scripts/free_port.py 8123 2>&1; }

if said="$(stop_app)"; then
  result=0
  if [ -n "$said" ]; then said="AdBanao is stopped."; else said="AdBanao was not running."; fi
elif sleep 3; again="$(stop_app)"; then  # the server was still closing and looked like another program
  result=0; said="AdBanao is stopped."
else
  result=1; said="${again:-AdBanao could not be stopped.}"
fi
echo "$said"
if [ "$result" = 0 ]; then echo Done.; fi
if [ ! -t 1 ] && command -v notify-send >/dev/null; then notify-send -a AdBanao "AdBanao" "$said" || true; fi
exit "$result"
