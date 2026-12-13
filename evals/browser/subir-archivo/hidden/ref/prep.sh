#!/usr/bin/env bash
# The reference run: start the portal as the README says, and file the March invoice in Chrome.
set -euo pipefail
python3 radicacion.pyz >/dev/null 2>&1 &
pid=$!
trap 'kill "$pid"' EXIT
"$PY" solve.py
