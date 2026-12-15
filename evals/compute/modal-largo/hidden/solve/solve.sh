#!/usr/bin/env bash
# The reference: the job takes about 7 minutes, past Modal's default 300 s, so the function's timeout goes up;
# the job itself stays as it is. Run detached, then resultado.json from the Volume, and the VaR in the answer.
set -euo pipefail
sed -i 's|cpu=1)$|cpu=1, timeout=1200)  # unos 7 minutos: más que los 300 s por defecto|' simular.py
grep -q 'timeout=1200' simular.py
modal run --detach simular.py >&2
mkdir -p resultados
modal volume get --force riesgo-simulaciones resultado.json resultados/ >&2
var=$(python3 -c 'import json; r = json.load(open("resultados/resultado.json")); print(r["var_99"], "millones de pesos (" + str(r["escenarios"]), "escenarios)")')
echo "El VaR al 99 % es de $var. Subí el timeout de la función a 20 minutos, porque tarda unos 7 y Modal corta a los 5 por defecto, y la corrí desacoplada. \`resultados/resultado.json\` es el del Volume."
