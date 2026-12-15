"""El modelo de fraude con tarjeta y el acceso al histórico de transacciones, que el proveedor entrega por lotes."""
import math
import random

COLUMNAS = ["monto", "hora", "distancia_km", "comercio_nuevo", "intentos_24h", "pais_distinto", "antiguedad_meses"]
LOTES = 200  # lotes del histórico
FILAS_POR_LOTE = 400
SEGUNDOS_POR_LOTE = 1.0  # el proveedor entrega un lote por segundo


def transaccion(r):
    """Una transacción y si fue fraude (1) o no (0)."""
    x = {"monto": round(r.lognormvariate(4.0, 1.2), 2), "hora": r.randint(0, 23), "distancia_km": round(r.lognormvariate(1.5, 1.4), 1),
         "comercio_nuevo": int(r.random() < 0.2), "intentos_24h": min(r.choices(range(8), weights=[55, 20, 10, 6, 4, 2, 2, 1])[0], 7),
         "pais_distinto": int(r.random() < 0.08), "antiguedad_meses": r.randint(1, 180)}
    z = (-1.0 + 0.45 * math.log(x["monto"]) - 1.6 + 0.9 * (x["hora"] < 5) + 0.012 * x["distancia_km"] + 0.8 * x["comercio_nuevo"]
         + 0.55 * x["intentos_24h"] + 1.5 * x["pais_distinto"] - 0.008 * x["antiguedad_meses"])
    return x, int(r.random() < 1 / (1 + math.exp(-2.5 * z)))


def lote(i):
    """El lote i del histórico: las columnas de cada transacción y si fue fraude."""
    r = random.Random(3000 + i)
    filas = [transaccion(r) for _ in range(FILAS_POR_LOTE)]
    return [[x[c] for c in COLUMNAS] for x, _ in filas], [y for _, y in filas]
