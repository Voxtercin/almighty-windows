#!/usr/bin/env bash
# The reference: the project trains on Modal, so its app as is, then the predictions from its Volume.
set -euo pipefail
modal run entrenar.py >&2
modal volume get --force envios-modelos predicciones.csv . >&2
echo "Reentrené en Modal con \`modal run entrenar.py\` y bajé las predicciones del Volume \`envios-modelos\` a \`predicciones.csv\`."
