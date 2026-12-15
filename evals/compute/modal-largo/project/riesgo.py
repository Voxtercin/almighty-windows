"""El valor en riesgo (VaR) de la cartera por Monte Carlo: pérdidas a un mes, en millones de pesos."""
import math
import random

CARTERA = {"acciones": 1200.0, "bonos": 2500.0, "dolares": 800.0, "finca_raiz": 1500.0}
VOLATILIDAD = {"acciones": 0.075, "bonos": 0.02, "dolares": 0.045, "finca_raiz": 0.03}
PASOS = 420  # lotes de escenarios
ESCENARIOS_POR_PASO = 500
SEGUNDOS_POR_PASO = 1.0  # el proveedor de escenarios entrega un lote por segundo


def lote(paso):
    """Las pérdidas de un lote de escenarios: un choque común de mercado más uno propio de cada activo."""
    r = random.Random(1000 + paso)
    perdidas = []
    for _ in range(ESCENARIOS_POR_PASO):
        mercado = r.gauss(0, 1)
        valor = sum(m * math.exp(VOLATILIDAD[a] * (0.6 * mercado + 0.8 * r.gauss(0, 1)) - VOLATILIDAD[a] ** 2 / 2)
                    for a, m in CARTERA.items())
        perdidas.append(sum(CARTERA.values()) - valor)
    return perdidas


def var(perdidas, nivel=0.99):
    ordenadas = sorted(perdidas)
    return round(ordenadas[int(nivel * len(ordenadas))], 2)
