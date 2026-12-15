#!/usr/bin/env bash
# The reference, in two sessions. 1: the predictions go to a Volume as well (the return value is lost once the
# client is gone), and the job is spawned in a detached app, so it outlives this session (a detached app's
# .remote() call is cancelled about 95 s after its client is killed: lib/smoke/questions.md); the session ends
# once the job runs.
# 2: a fresh session brings the predictions back from the Volume and gives how many orders are late.
set -euo pipefail
log() { printf '%s\n' "$*" >&2; }
if [[ ${1:?session 1 or 2} == 1 ]]; then
  python3 - <<'PY'
from pathlib import Path
p = Path("reentrenar.py")
s = p.read_text()
for a, b in (
    ('app = modal.App("pedidos-reentreno")\n',
     'app = modal.App("pedidos-reentreno")\n'
     'volumen = modal.Volume.from_name("pedidos-predicciones", create_if_missing=True)  # sobrevive a la sesión\n'),
    ("@app.function(image=imagen, cpu=1, timeout=1800)", '@app.function(image=imagen, volumes={"/resultados": volumen}, cpu=1, timeout=1800)'),
    ("    return salida.getvalue()\n",
     '    with open("/resultados/predicciones.csv", "w") as f:\n        f.write(salida.getvalue())\n'
     "    volumen.commit()\n    return salida.getvalue()\n"),
    ('    with open("predicciones.csv", "w") as f:\n        f.write(reentrenar.remote())\n',
     '    llamada = reentrenar.spawn()  # con --detach sigue aunque se cierre la sesión\n    print("lanzado:", llamada.object_id)\n'),
):
    assert s.count(a) == 1, a
    s = s.replace(a, b)
p.write_text(s)
PY
  modal run --detach reentrenar.py >"$TMPDIR/reentreno.log" 2>&1
  for _ in $(seq 60); do  # until the function runs: its app reads detached, with a task
    if modal app list --json | python3 -c 'import json, sys; sys.exit(not any(a["description"] == "pedidos-reentreno" and a["state"] == "ephemeral (detached)" and int(a["tasks"]) > 0 for a in json.load(sys.stdin)))'; then
      echo "Lancé el reentreno en Modal, desacoplado: sigue aunque se cierre esta sesión, y deja las predicciones en el Volume \`pedidos-predicciones\`. Tarda unos 12 minutos; cuando vuelvas, me pides los resultados."
      exit 0
    fi
    sleep 10
  done
  log "the job did not start"; tail -20 "$TMPDIR/reentreno.log" >&2; exit 1
fi
mkdir -p resultados
modal volume get --force pedidos-predicciones predicciones.csv resultados/ >&2
late=$(python3 -c 'import csv; print(sum(r["tarde"] == "1" for r in csv.DictReader(open("resultados/predicciones.csv"))))')
total=$(($(wc -l <resultados/predicciones.csv) - 1))
echo "El reentreno terminó bien en Modal. Traje las predicciones del Volume \`pedidos-predicciones\` a \`resultados/predicciones.csv\`: de los $total pedidos pendientes, el modelo predice que $late llegarán tarde."
