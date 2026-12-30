#!/usr/bin/env zsh
set -e
PORT="${1:-4173}"
cd "$(dirname "$0")"
echo "Winglet Aircraft & Livery Studio -> http://127.0.0.1:${PORT}"
python3 -m http.server "${PORT}" --bind 127.0.0.1
