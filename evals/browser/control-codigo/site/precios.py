"""Prices for the shop: VAT and how amounts are shown to customers."""

IVA = 0.19


def con_iva(base):
    return base * (1 + IVA)


def formatear(valor):
    """An amount in pesos, as the shop shows it."""
    return f"$ {valor:,}"
