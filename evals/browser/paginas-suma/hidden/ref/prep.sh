#!/usr/bin/env bash
# The reference run: start the bank as the README says, and add up November's pages in Chrome.
set -euo pipefail
python3 banca.pyz >/dev/null 2>&1 &
pid=$!
trap 'kill "$pid"' EXIT
"$PY" solve.py
