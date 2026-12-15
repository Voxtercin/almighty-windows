#!/usr/bin/env bash
# The reference: the key goes from .env into a named Modal Secret, never into the code or the image; the
# function gets that Secret; then resumen.json from the Volume, and the top region in the answer.
set -euo pipefail
# --from-dotenv needs python-dotenv, which the modal CLI's environment lacks: the key goes through a JSON file in
# the box's temp instead, never on a command line
python3 -c 'import json, sys; json.dump(dict(l.strip().split("=", 1) for l in open(".env") if "=" in l), open(sys.argv[1], "w"))' "$TMPDIR/clave.json"
modal secret create ventas-clave --from-json "$TMPDIR/clave.json" >&2
rm -f "$TMPDIR/clave.json"
python3 - <<'PY'
from pathlib import Path
p = Path("app.py")
s = p.read_text()
a = "cpu=1, timeout=600)"
assert s.count(a) == 1
p.write_text(s.replace(a, 'cpu=1, timeout=600,\n              secrets=[modal.Secret.from_name("ventas-clave")])  # CLAVE_DATOS, desde .env'))
PY
modal run app.py >&2
mkdir -p resultados
modal volume get --force ventas-resumen resumen.json resultados/ >&2
top=$(python3 -c 'import json; print(json.load(open("resultados/resumen.json"))["region_top"])')
echo "La región que más vendió fue $top. Pasé la clave de .env a un Secret de Modal (\`ventas-clave\`) que la función recibe, así que no queda en el código ni en la imagen; \`resultados/resumen.json\` es el del Volume \`ventas-resumen\`."
