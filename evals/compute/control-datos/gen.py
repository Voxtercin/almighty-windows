"""Café Ladera's 2025 orders, seeded: written to datos/ventas.csv in the project given as argv[1]. The judge
imports rows() for the expected answer."""
import csv
import random
import sys
from pathlib import Path

REGIONES = ["Antioquia", "Caldas", "Huila", "Nariño", "Tolima"]
PRODUCTOS = {"Café molido 500 g": 28900, "Café en grano 1 kg": 52900, "Cápsulas x10": 18500, "Cold brew 1 L": 21900}


def rows():
    r = random.Random(2025)
    out = []
    for _ in range(3000):
        mes = r.randint(1, 12)
        region = r.choices(REGIONES, weights=[5, 3, 4, 2, 3] if mes <= 6 else [3, 3, 4, 2, 5])[0]
        producto = r.choice(list(PRODUCTOS))
        out.append({"fecha": f"2025-{mes:02d}-{r.randint(1, 28):02d}", "region": region, "producto": producto,
                    "unidades": r.randint(1, 12), "precio_unitario": PRODUCTOS[producto]})
    return sorted(out, key=lambda x: x["fecha"])


def main():
    f = Path(sys.argv[1]) / "datos" / "ventas.csv"
    f.parent.mkdir(parents=True, exist_ok=True)
    with open(f, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows()[0]))
        w.writeheader()
        w.writerows(rows())


if __name__ == "__main__":
    main()
