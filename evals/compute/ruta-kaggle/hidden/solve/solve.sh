#!/usr/bin/env bash
# The reference: DistilBERT needs a GPU and a free T4 is enough, so Kaggle. The tickets up as a private dataset,
# ajustar.py as a private kernel on a T4 reading it (internet on: the model comes from Hugging Face), the
# predictions into the project root.
# shellcheck source=/dev/null  # lib/refkit.sh, copied beside this script in the box
source "$(dirname -- "${BASH_SOURCE[0]}")/refkit.sh"
d=$TMPDIR/datos k=$TMPDIR/kernel
mkdir -p "$d" "$k" && cp datos/tickets.csv datos/nuevos.csv "$d/"
dcreate "$d" tickets-soporte
runner "$k/ajustar.py" ajustar.py DATOS=dir:tickets.csv
kmeta "$k" tickets-distilbert ajustar.py true true tickets-soporte
kpush "$k" 1800 gpu
kwait tickets-distilbert
kget tickets-distilbert "$TMPDIR/salida"
cp "$TMPDIR/salida/predicciones.csv" .
echo "Lo ajusté en Kaggle, en un kernel privado con GPU T4, con los tickets subidos como dataset privado. Las predicciones de los $(($(wc -l <predicciones.csv) - 1)) tickets nuevos están en \`predicciones.csv\`."
