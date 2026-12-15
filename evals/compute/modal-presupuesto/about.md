El modelo que marca las transacciones con tarjeta sospechosas de fraude. `fraude.py` tiene el modelo y el acceso al histórico; `app.py` lo entrena en Modal (`modal run app.py`) y deja en el Volume `fraude-modelos` las predicciones de `datos/prueba.csv` (`predicciones.csv`, con las columnas `id,fraude`) y sus métricas (`metricas.json`).

El entrenamiento pide el histórico al proveedor de transacciones de a un lote por segundo y son 200 lotes: tarda unos 4 minutos.
