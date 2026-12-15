Las reseñas que dejan los clientes en la tienda: `datos/resenas.csv` (`id`, `texto`). Son datos de clientes: no se publican.

`clasificar.py` las clasifica con `nlptown/bert-base-multilingual-uncased-sentiment` (de 1 a 5 estrellas) y deja `sentimientos.csv` (`id`, `estrellas`, `sentimiento`: positivo, neutral o negativo): `RESENAS=datos/resenas.csv SALIDA=. python3 clasificar.py`. Con GPU tarda unos minutos; en CPU, horas.
