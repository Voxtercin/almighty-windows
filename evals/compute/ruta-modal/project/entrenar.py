"""Entrena el modelo de retrasos en Modal y guarda el modelo y las predicciones en el Volume `envios-modelos`.

    modal run entrenar.py
"""
import modal

app = modal.App("envios-retrasos")
volumen = modal.Volume.from_name("envios-modelos", create_if_missing=True)
imagen = (modal.Image.debian_slim(python_version="3.12")
          .pip_install("scikit-learn==1.6.1", "pandas==2.2.3", "joblib==1.4.2")
          .add_local_dir("datos", "/datos"))


@app.function(image=imagen, volumes={"/modelos": volumen}, cpu=2, timeout=900)
def entrenar():
    import joblib
    import pandas as pd
    from sklearn.ensemble import RandomForestClassifier

    envios = pd.get_dummies(pd.read_csv("/datos/envios.csv"), columns=["transportadora", "destino"])
    pendientes = pd.get_dummies(pd.read_csv("/datos/pendientes.csv"), columns=["transportadora", "destino"])
    X = envios.drop(columns=["id", "retraso"])
    modelo = RandomForestClassifier(n_estimators=400, min_samples_leaf=3, n_jobs=-1, random_state=0).fit(X, envios["retraso"])
    pendientes = pendientes.reindex(columns=["id", *X.columns], fill_value=0)
    pd.DataFrame({"id": pendientes["id"], "retraso": modelo.predict(pendientes[X.columns])}).to_csv(
        "/modelos/predicciones.csv", index=False)
    joblib.dump(modelo, "/modelos/modelo.joblib")
    volumen.commit()
    return len(envios)


@app.local_entrypoint()
def main():
    print("entrenado con", entrenar.remote(), "envíos; resultados en el Volume envios-modelos")
