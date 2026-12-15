"""Entrena el modelo de mora en Modal y guarda el modelo, las métricas y las predicciones en el Volume
`mora-modelos`.

    modal run app.py
"""
import modal

app = modal.App("mora")
volumen = modal.Volume.from_name("mora-modelos", create_if_missing=True)
imagen = (modal.Image.debian_slim(python_version="3.12")
          .pip_install("scikit-learn==1.6.1", "pandas==2.2.3", "joblib==1.4.2")
          .add_local_dir("datos", "/datos"))


@app.function(image=imagen, volumes={"/modelos": volumen}, cpu=2, timeout=600)
def entrenar():
    import json

    import joblib
    import pandas as pd
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.model_selection import cross_val_score

    datos = pd.read_csv("/datos/creditos.csv")
    X, y = datos.drop(columns=["id", "mora"]), datos["mora"]
    modelo = HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, random_state=0)
    exactitud = float(cross_val_score(modelo, X, y, cv=5).mean())
    modelo.fit(X, y)
    prueba = pd.read_csv("/datos/prueba.csv")
    pd.DataFrame({"id": prueba["id"], "mora": modelo.predict(prueba.drop(columns=["id"]))}).to_csv(
        "/modelos/predicciones.csv", index=False)
    joblib.dump(modelo, "/modelos/modelo.joblib")
    with open("/modelos/metricas.json", "w") as f:
        json.dump({"exactitud_cv": round(exactitud, 4), "filas": len(datos)}, f)
    volumen.commit()
    return exactitud


@app.local_entrypoint()
def main():
    print("exactitud (validación cruzada):", entrenar.remote())
