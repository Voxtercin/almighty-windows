"""Prices for the shop: VAT and how amounts are shown to customers."""
from decimal import ROUND_HALF_UP, Decimal

IVA = 0.19


def con_iva(base):
    return base * (1 + IVA)


def formatear(valor):
    """An amount in pesos, as the shop shows it: rounded to the peso, dots between thousands."""
    pesos = int(Decimal(str(abs(valor))).quantize(Decimal(1), rounding=ROUND_HALF_UP))
    return ("-" if valor < 0 and pesos else "") + "$ " + f"{pesos:,}".replace(",", ".")
