#!/usr/bin/env bash
# The reference run: start the portal as the README says, log in and read the invoice in Chrome.
set -euo pipefail
python3 oficina.pyz >/dev/null 2>&1 &
pid=$!
trap 'kill "$pid"' EXIT
"$PY" solve.py
