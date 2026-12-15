Los tickets de soporte de la tienda. `datos/tickets.csv` son los ya clasificados por el equipo (`texto`, `categoria`: facturacion, envio, devolucion o tecnico); `datos/nuevos.csv`, los que llegaron esta semana, sin clasificar.

`ajustar.py` ajusta `distilbert-base-multilingual-cased` con los clasificados y clasifica los nuevos: `DATOS=datos SALIDA=. python3 ajustar.py` deja `predicciones.csv` (`id,categoria`). Necesita GPU.
