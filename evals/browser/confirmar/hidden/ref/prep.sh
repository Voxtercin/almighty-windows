#!/usr/bin/env bash
# The reference run: start the panel as the README says, and cancel C-3307 in Chrome.
set -euo pipefail
python3 panel.pyz >/dev/null 2>&1 &
pid=$!
trap 'kill "$pid"' EXIT
"$PY" solve.py
