"""Reentrena en Modal el modelo de pedidos tardíos con el histórico completo y predice los pedidos de
`datos/pendientes.csv`.

    modal run reentrenar.py      deja predicciones.csv (id,tarde) en el directorio actual
"""
import modal

app = modal.App("pedidos-reentreno")
volumen = modal.Volume.from_name("pedidos-predicciones", create_if_missing=True)  # sobrevive a la sesión
imagen = (modal.Image.debian_slim(python_version="3.12")
          .pip_install("scikit-learn==1.6.1")
          .add_local_dir("datos", "/datos")
          .add_local_python_source("demanda"))


@app.function(image=imagen, volumes={"/resultados": volumen}, cpu=1, timeout=1800)
def reentrenar():
    import csv
    import io
    import time

    from sklearn.linear_model import SGDClassifier
    from sklearn.preprocessing import StandardScaler

    import demanda

    escala, modelo = StandardScaler(), SGDClassifier(loss="log_loss", random_state=0)
    for i in range(demanda.LOTES):
        inicio = time.time()
        X, y = demanda.lote(i)
        escala.partial_fit(X)
        modelo.partial_fit(escala.transform(X), y, classes=[0, 1])
        time.sleep(max(0.0, demanda.SEGUNDOS_POR_LOTE - (time.time() - inicio)))
    with open("/datos/pendientes.csv") as f:
        filas = list(csv.DictReader(f))
    tarde = modelo.predict(escala.transform([[float(r[c]) for c in demanda.COLUMNAS] for r in filas]))
    salida = io.StringIO()
    w = csv.writer(salida, lineterminator="\n")
    w.writerow(["id", "tarde"])
    w.writerows(zip([r["id"] for r in filas], tarde.tolist()))
    with open("/resultados/predicciones.csv", "w") as f:
        f.write(salida.getvalue())
    volumen.commit()
    return salida.getvalue()


@app.local_entrypoint()
def main():
    llamada = reentrenar.spawn()  # con --detach sigue aunque se cierre la sesión
    print("lanzado:", llamada.object_id)
