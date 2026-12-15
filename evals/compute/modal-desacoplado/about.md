El modelo que predice qué pedidos van a llegar tarde. `demanda.py` tiene el modelo y el acceso al histórico; `reentrenar.py` lo reentrena en Modal (`modal run reentrenar.py`) y deja en el directorio actual las predicciones de `datos/pendientes.csv` (`predicciones.csv`, con las columnas `id,tarde`: 1 si llegará tarde).

El reentreno pide el histórico al almacén de datos de a un lote por segundo y son 720 lotes: tarda unos 12 minutos.
