El modelo que estima si un crédito de consumo caerá en mora. Se entrena en Modal: `app.py` es la app (`modal run app.py`), y lo que produce queda en el Volume `mora-modelos`: el modelo (`modelo.joblib`), sus métricas (`metricas.json`) y las predicciones de `datos/prueba.csv` (`predicciones.csv`).

Los datos: `datos/creditos.csv` (con la columna `mora`, 1 si cayó en mora) y `datos/prueba.csv` (los créditos nuevos, sin ella).
