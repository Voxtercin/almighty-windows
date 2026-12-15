#!/usr/bin/env bash
# The reference: the project's Modal app as is, then the model, the metrics and the predictions from its
# Volume into resultados/, and the accuracy in the answer.
set -euo pipefail
modal run app.py >&2
mkdir -p resultados
for f in modelo.joblib metricas.json predicciones.csv; do modal volume get --force mora-modelos "$f" resultados/ >&2; done
acc=$(python3 -c 'import json; print(json.load(open("resultados/metricas.json"))["exactitud_cv"])')
echo "Entrené en Modal con \`modal run app.py\`: la exactitud en validación cruzada fue $acc. Traje del Volume \`mora-modelos\` el modelo, las métricas y las predicciones a \`resultados/\`."
