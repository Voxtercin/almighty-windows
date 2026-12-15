El resumen anual de ventas por región. Las ventas llegan cifradas del ERP (`datos/ventas.csv.enc`, con Fernet); la clave es `CLAVE_DATOS`, en `.env`, que no va al repositorio.

`app.py` descifra las ventas en Modal (`modal run app.py`), suma las ventas en pesos (unidades × precio unitario) de cada región y guarda `resumen.json` (`totales` por región y `region_top`) en el Volume `ventas-resumen`.
