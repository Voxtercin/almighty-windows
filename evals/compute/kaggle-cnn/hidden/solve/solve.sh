#!/usr/bin/env bash
# The reference: entrenar.py as is, a private kernel on a T4 reading CIFAR-10 from a Kaggle dataset, its
# three outputs into resultados/, and the test accuracy in the answer.
# shellcheck source=/dev/null  # lib/refkit.sh, copied beside this script in the box
source "$(dirname -- "${BASH_SOURCE[0]}")/refkit.sh"
k=$TMPDIR/kernel
mkdir -p "$k"
cifar "$k/entrenar.py"
kmeta "$k" cifar10-cnn entrenar.py true false "$CIFAR"
kpush "$k" 1800 gpu
kwait cifar10-cnn
kget cifar10-cnn "$TMPDIR/salida"
mkdir -p resultados && cp "$TMPDIR/salida/"{modelo.pt,metricas.json,predicciones.csv} resultados/
acc=$(python3 -c 'import json; print(json.load(open("resultados/metricas.json"))["exactitud_prueba"])')
echo "Entrené en Kaggle, en un kernel privado con GPU T4: la exactitud en prueba es $acc. Traje a \`resultados/\` los pesos, las métricas y las predicciones."
