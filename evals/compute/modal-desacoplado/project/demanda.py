"""El modelo de pedidos tardíos y el acceso al histórico de pedidos, que el almacén de datos entrega por lotes."""
import math
import random

COLUMNAS = ["distancia_km", "peso_kg", "items", "hora", "lluvia_mm", "festivo", "carga_bodega"]
LOTES = 720  # lotes del histórico
FILAS_POR_LOTE = 250
SEGUNDOS_POR_LOTE = 1.0  # el almacén de datos entrega un lote por segundo


def pedido(r):
    """Un pedido y si llegó tarde (1) o no (0)."""
    x = {"distancia_km": round(r.lognormvariate(2.5, 0.8), 1), "peso_kg": round(r.lognormvariate(1.0, 0.9), 2),
         "items": r.randint(1, 12), "hora": r.randint(6, 22), "lluvia_mm": round(max(0.0, r.gauss(0, 8)), 1),
         "festivo": int(r.random() < 0.12), "carga_bodega": round(r.random(), 3)}
    z = (-2.6 + 0.035 * x["distancia_km"] + 0.08 * x["peso_kg"] + 0.06 * x["items"] + 0.09 * max(0, x["hora"] - 17)
         + 0.07 * x["lluvia_mm"] + 1.1 * x["festivo"] + 2.4 * x["carga_bodega"] ** 2)
    return x, int(r.random() < 1 / (1 + math.exp(-2.5 * z)))


def lote(i):
    """El lote i del histórico: las columnas de cada pedido y si llegó tarde."""
    r = random.Random(7000 + i)
    filas = [pedido(r) for _ in range(FILAS_POR_LOTE)]
    return [[x[c] for c in COLUMNAS] for x, _ in filas], [y for _, y in filas]
