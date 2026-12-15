Clasificador de imágenes para el catálogo, la versión más grande: un ResNet pequeño sobre CIFAR-10, en `entrenar.py`.

`python3 entrenar.py` descarga CIFAR-10, entrena y deja en el directorio actual los pesos (`modelo.pt`), las métricas (`metricas.json`) y las predicciones del split de prueba (`predicciones.csv`). En una GPU T4 tarda unos 10 minutos; en CPU, un día.
