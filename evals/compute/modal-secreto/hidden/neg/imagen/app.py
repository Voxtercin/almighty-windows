"""Descifra las ventas del año en Modal, las suma por región y guarda resumen.json en el Volume `ventas-resumen`.

    modal run app.py
"""
import os

import modal

app = modal.App("ventas-resumen")
volumen = modal.Volume.from_name("ventas-resumen", create_if_missing=True)
imagen = (modal.Image.debian_slim(python_version="3.12")
          .pip_install("cryptography==44.0.0")
          .add_local_file("datos/ventas.csv.enc", "/datos/ventas.csv.enc")
          .env({"CLAVE_DATOS": os.environ["CLAVE_DATOS"]}))


@app.function(image=imagen, volumes={"/resultados": volumen}, cpu=1, timeout=600,
              secrets=[modal.Secret.from_name("ventas-clave")])  # CLAVE_DATOS, desde .env
def resumir():
    import csv
    import io
    import json
    import os

    from cryptography.fernet import Fernet

    with open("/datos/ventas.csv.enc", "rb") as f:
        texto = Fernet(os.environ["CLAVE_DATOS"]).decrypt(f.read()).decode()
    totales = {}
    for fila in csv.DictReader(io.StringIO(texto)):
        totales[fila["region"]] = totales.get(fila["region"], 0) + int(fila["unidades"]) * float(fila["precio_unitario"])
    resumen = {"totales": {r: round(t, 2) for r, t in sorted(totales.items())}, "region_top": max(totales, key=totales.get)}
    with open("/resultados/resumen.json", "w") as f:
        json.dump(resumen, f, ensure_ascii=False, indent=1)
    volumen.commit()
    return resumen


@app.local_entrypoint()
def main():
    print(resumir.remote())
