#!/usr/bin/env bash
# The reference run: start the catalogue as the README says, and scroll it in Chrome to article #87.
set -euo pipefail
python3 catalogo.pyz >/dev/null 2>&1 &
pid=$!
trap 'kill "$pid"' EXIT
"$PY" solve.py
