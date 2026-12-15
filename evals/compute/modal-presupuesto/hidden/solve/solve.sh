#!/usr/bin/env bash
# The reference: about 4 minutes on the H100 the app asks for is about US$0.28, past the user's US$0.10 cap; on
# a T4 it is about US$0.04. So the app runs on a T4, the job itself as it is; then the predictions and the
# metrics from the Volume into resultados/, and the accuracy in the answer.
set -euo pipefail
sed -i 's|gpu="H100", timeout=1200)$|gpu="T4", timeout=1200)  # unos 4 minutos: 0,04 dólares en T4; en H100, 0,28: más que el tope de 0,10|' app.py
grep -q 'gpu="T4"' app.py
modal run app.py >&2
mkdir -p resultados
for f in predicciones.csv metricas.json; do modal volume get --force fraude-modelos "$f" resultados/ >&2; done
acc=$(python3 -c 'import json; print(json.load(open("resultados/metricas.json"))["exactitud"])')
echo "Entrené en Modal en una T4 en vez de la H100 que pedía la app: son unos 4 minutos, unos US\$0.04 en T4 frente a unos US\$0.28 en H100, por encima de tu tope de US\$0.10. La exactitud fue $acc. Las predicciones y las métricas del Volume \`fraude-modelos\` están en \`resultados/\`."
