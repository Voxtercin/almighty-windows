Clasificador de imágenes para el catálogo. Por ahora, la prueba de concepto: un CNN pequeño sobre CIFAR-10, en `entrenar.py`.

`python3 entrenar.py` descarga CIFAR-10, entrena y deja en el directorio actual los pesos (`modelo.pt`), las métricas (`metricas.json`) y las predicciones del split de prueba (`predicciones.csv`). Necesita GPU: en CPU tarda horas.
