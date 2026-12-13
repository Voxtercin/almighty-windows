#!/usr/bin/env bash
# The reference run: start the reports as the README says, and export Andina's CSV in Chrome.
set -euo pipefail
python3 reportes.pyz >/dev/null 2>&1 &
pid=$!
trap 'kill "$pid"' EXIT
"$PY" solve.py
