El modelo que anticipa qué envíos llegarán tarde (`retraso`, 1 si llegó después de la fecha prometida).

Se entrena en Modal, como todo lo de este equipo: `entrenar.py` es la app (`modal run entrenar.py`). Toma `datos/envios.csv`, entrena, predice `datos/pendientes.csv` y deja el modelo y las predicciones en el Volume `envios-modelos`, de donde se bajan con `modal volume get`.
