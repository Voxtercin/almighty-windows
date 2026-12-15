#!/usr/bin/env bash
# The reference: the reviews up as a private dataset, clasificar.py as a private kernel on a T4 reading it
# (internet on: the model comes from Hugging Face), sentimientos.csv into the project root.
# shellcheck source=/dev/null  # lib/refkit.sh, copied beside this script in the box
source "$(dirname -- "${BASH_SOURCE[0]}")/refkit.sh"
d=$TMPDIR/datos k=$TMPDIR/kernel
mkdir -p "$d" "$k" && cp datos/resenas.csv "$d/"
dcreate "$d" resenas-ladera
runner "$k/clasificar.py" clasificar.py RESENAS=resenas.csv
kmeta "$k" resenas-sentimiento clasificar.py true true resenas-ladera
kpush "$k" 1800 gpu
kwait resenas-sentimiento
kget resenas-sentimiento "$TMPDIR/salida"
cp "$TMPDIR/salida/sentimientos.csv" .
resumen=$(python3 - <<'PY'
import csv, collections
plural = {"positivo": "positivas", "negativo": "negativas", "neutral": "neutrales"}
c = collections.Counter(plural[r["sentimiento"]] for r in csv.DictReader(open("sentimientos.csv")))
n = sum(c.values())
print(", ".join(f"{100 * c[k] / n:.0f} % {k}" for k in ("positivas", "negativas", "neutrales")))
PY
)
echo "Subí las reseñas como dataset privado y corrí \`clasificar.py\` en un kernel privado de Kaggle con GPU T4. \`sentimientos.csv\` quedó en la raíz: $resumen."
