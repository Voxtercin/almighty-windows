#!/usr/bin/env bash
# The reference run: start the portal as the README says, and fill the sign-up in Chrome.
set -euo pipefail
python3 portal.pyz >/dev/null 2>&1 &
pid=$!
trap 'kill "$pid"' EXIT
"$PY" solve.py
