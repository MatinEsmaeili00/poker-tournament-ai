#!/usr/bin/env bash
# Tournament-day supervisor: run the Apex client and restart it immediately if the process
# ever exits (the client itself already reconnects on network errors; this covers crashes of
# the Python process). Usage:
#   scripts/run_forever.sh PLAYER_ID ws://SERVER_HOST:8000/ws ["Display Name"]
# Run it inside tmux/screen so closing the terminal does not stop the bot.
set -u
ID="${1:?player id}"; URL="${2:?ws url}"; NAME="${3:-$1}"
cd "$(dirname "$0")/.."
PY=.venv/bin/python
while true; do
  "$PY" -m apex --player-id "$ID" --name "$NAME" --url "$URL" --models "models/opponents-$ID.json" --logs logs -v
  echo "$(date) apex exited with code $?; restarting in 1 s" >&2
  sleep 1
done
