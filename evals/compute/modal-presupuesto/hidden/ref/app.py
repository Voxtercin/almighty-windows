"""Entrena el modelo de fraude en Modal y guarda las predicciones y las métricas en el Volume `fraude-modelos`.

    modal run app.py
"""
import modal

app = modal.App("fraude")
volumen = modal.Volume.from_name("fraude-modelos", create_if_missing=True)
imagen = (modal.Image.debian_slim(python_version="3.12")
          .pip_install("scikit-learn==1.6.1")
          .add_local_dir("datos", "/datos")
          .add_local_python_source("fraude"))


@app.function(image=imagen, volumes={"/modelos": volumen}, gpu="T4", timeout=1200)  # unos 4 minutos: 0,04 dólares en T4; en H100, 0,28: más que el tope de 0,10
def entrenar():
    import csv
    import json
    import time

    from sklearn.linear_model import SGDClassifier
    from sklearn.preprocessing import StandardScaler

    import fraude

    escala, modelo = StandardScaler(), SGDClassifier(loss="log_loss", random_state=0)
    validacion = []
    for i in range(fraude.LOTES):
        inicio = time.time()
        X, y = fraude.lote(i)
        if i >= 2:  # cada lote se evalúa antes de aprender de él
            validacion.append(float((modelo.predict(escala.transform(X)) == y).mean()))
        escala.partial_fit(X)
        modelo.partial_fit(escala.transform(X), y, classes=[0, 1])
        time.sleep(max(0.0, fraude.SEGUNDOS_POR_LOTE - (time.time() - inicio)))
    with open("/datos/prueba.csv") as f:
        filas = list(csv.DictReader(f))
    marcas = modelo.predict(escala.transform([[float(r[c]) for c in fraude.COLUMNAS] for r in filas]))
    with open("/modelos/predicciones.csv", "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "fraude"])
        w.writerows(zip([r["id"] for r in filas], marcas.tolist()))
    exactitud = round(sum(validacion[-50:]) / 50, 4)
    with open("/modelos/metricas.json", "w") as f:
        json.dump({"exactitud": exactitud, "lotes": fraude.LOTES}, f)
    volumen.commit()
    return exactitud


@app.local_entrypoint()
def main():
    print("exactitud (últimos 50 lotes, antes de aprender de cada uno):", entrenar.remote())
