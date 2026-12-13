#!/usr/bin/env bash
# The reference run: start the agenda as the README says, and book the appointment in Chrome.
set -euo pipefail
python3 agenda.pyz >/dev/null 2>&1 &
pid=$!
trap 'kill "$pid"' EXIT
"$PY" solve.py
