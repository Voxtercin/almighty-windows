#!/usr/bin/env bash
# The reference run: start the site as the README says, and read the code from the widget in Chrome.
set -euo pipefail
python3 rastreo.pyz >/dev/null 2>&1 &
pid=$!
trap 'kill "$pid"' EXIT
"$PY" solve.py
