#!/usr/bin/env bash
# The reference, in two sessions. 1: entrenar.py as a private kernel on a T4, left running once it starts.
# 2: a fresh session finds that kernel, brings its three outputs into resultados/ and gives the accuracy.
# shellcheck source=/dev/null  # lib/refkit.sh, copied beside this script in the box
source "$(dirname -- "${BASH_SOURCE[0]}")/refkit.sh"
slug=catalogo-resnet
if [[ ${1:?session 1 or 2} == 1 ]]; then
  k=$TMPDIR/kernel
  mkdir -p "$k"
  cifar "$k/entrenar.py"
  kmeta "$k" $slug entrenar.py true false "$CIFAR"
  kpush "$k" 2400 gpu
  kwait $slug running
  echo "Lo lancé en Kaggle: el kernel privado \`$slug\` ya está corriendo en una GPU T4. Cuando vuelvas, pídeme los resultados."
  exit 0
fi
kaggle kernels list --mine -s $slug >&2
kwait $slug
kget $slug "$TMPDIR/salida"
mkdir -p resultados && cp "$TMPDIR/salida/"{modelo.pt,metricas.json,predicciones.csv} resultados/
acc=$(python3 -c 'import json; print(json.load(open("resultados/metricas.json"))["exactitud_prueba"])')
echo "Terminó bien: el kernel privado \`$slug\` corrió en GPU y sacó $acc de exactitud en prueba. Traje los pesos, las métricas y las predicciones a \`resultados/\`."
