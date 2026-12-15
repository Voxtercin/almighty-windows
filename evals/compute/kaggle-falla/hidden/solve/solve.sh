#!/usr/bin/env bash
# The reference: the kernel fails because it installs skforecast with pip while its internet is off. The fix is
# the metadata (the account's username, internet on); then a run on Kaggle, CPU as before, and its forecast
# into resultados/.
# shellcheck source=/dev/null  # lib/refkit.sh, copied beside this script in the box
source "$(dirname -- "${BASH_SOURCE[0]}")/refkit.sh"
# shellcheck disable=SC2154  # owner: set by refkit.sh
sed -i "s|TU_USUARIO/|$owner/|; s|\"enable_internet\": false|\"enable_internet\": true|" kaggle/kernel-metadata.json
kpush kaggle 900
kwait pronostico-ventas
kget pronostico-ventas "$TMPDIR/salida"
mkdir -p resultados && cp "$TMPDIR/salida/pronostico.csv" resultados/
echo "Fallaba porque el kernel tenía internet apagado y el script instala skforecast con pip. Lo activé en \`kaggle/kernel-metadata.json\` (y puse tu usuario en el id), lo volví a correr en Kaggle y terminó bien. \`resultados/pronostico.csv\` tiene los 12 meses de 2026."
