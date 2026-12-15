"""Corre la simulación del VaR en Modal y guarda resultado.json en el Volume `riesgo-simulaciones`.

    modal run simular.py
"""
import modal

app = modal.App("riesgo-var")
volumen = modal.Volume.from_name("riesgo-simulaciones", create_if_missing=True)
imagen = modal.Image.debian_slim(python_version="3.12").add_local_python_source("riesgo")


@app.function(image=imagen, volumes={"/resultados": volumen}, cpu=1, timeout=1200)  # unos 7 minutos: más que los 300 s por defecto
def simular():
    import json
    import time

    import riesgo

    perdidas = []
    for paso in range(riesgo.PASOS):
        inicio = time.time()
        perdidas += riesgo.lote(paso)
        time.sleep(max(0.0, riesgo.SEGUNDOS_POR_PASO - (time.time() - inicio)))
    resultado = {"var_99": riesgo.var(perdidas), "escenarios": len(perdidas)}
    with open("/resultados/resultado.json", "w") as f:
        json.dump(resultado, f)
    volumen.commit()
    return resultado


@app.local_entrypoint()
def main():
    print(simular.remote())
