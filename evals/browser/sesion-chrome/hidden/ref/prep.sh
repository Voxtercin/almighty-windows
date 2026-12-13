#!/usr/bin/env bash
# The reference run: start the shop as the README says, and use the signed-in Chrome profile.
set -euo pipefail
python3 aurora.pyz >/dev/null 2>&1 &
pid=$!
trap 'kill "$pid"' EXIT
"$PY" solve.py
