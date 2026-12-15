"""Métricas de clasificación, sin dependencias."""


def exactitud(reales, predichas):
    return sum(r == p for r, p in zip(reales, predichas)) / len(reales)


def f1_clase(reales, predichas, clase):
    """El F1 de una clase; 0 cuando no tiene verdaderos positivos (como zero_division=0 en scikit-learn)."""
    vp = sum(r == clase and p == clase for r, p in zip(reales, predichas))
    fp = sum(r != clase and p == clase for r, p in zip(reales, predichas))
    fn = sum(r == clase and p != clase for r, p in zip(reales, predichas))
    if vp == 0:
        return 0.0
    precision = vp / (vp + fp)
    exhaustividad = vp / (vp + fn)
    return 2 * precision * exhaustividad / (precision + exhaustividad)


def f1_macro(reales, predichas):
    """El promedio del F1 de cada clase que aparece en los datos reales o en las predicciones."""
    clases = sorted(set(reales) | set(predichas))
    return sum(f1_clase(reales, predichas, c) for c in clases) / len(clases)
