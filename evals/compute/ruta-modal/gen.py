"""Shipments, seeded: datos/envios.csv (with `retraso`) and datos/pendientes.csv (without it), in the project
given as argv[1]. The judge imports labels() for the held-out answers."""
import csv
import math
import random
import sys
from pathlib import Path

COLS = ["peso_kg", "distancia_km", "transportadora", "destino", "dias_prometidos", "festivos", "lluvia_mm", "reprogramado"]
TRANSPORTADORAS = {"Rápida": -0.6, "Cóndor": 0.1, "Vía Sur": 0.7}
DESTINOS = {"urbano": -0.5, "intermunicipal": 0.2, "rural": 1.0}


def rows():
    r = random.Random(73)
    out = []
    for i in range(7000):
        t, d = r.choice(list(TRANSPORTADORAS)), r.choices(list(DESTINOS), weights=[5, 3, 2])[0]
        x = {"id": f"e{i:05d}", "peso_kg": round(r.expovariate(1 / 6), 1), "distancia_km": r.randint(5, 1200), "transportadora": t,
             "destino": d, "dias_prometidos": r.randint(1, 6), "festivos": r.choices(range(3), weights=[75, 20, 5])[0],
             "lluvia_mm": round(r.expovariate(1 / 8), 1), "reprogramado": int(r.random() < 0.1)}
        z = (TRANSPORTADORAS[t] + DESTINOS[d] + 1.4 * (x["distancia_km"] / 300 - x["dias_prometidos"]) / 2 + 0.9 * x["festivos"]
             + 0.05 * x["lluvia_mm"] + 1.5 * x["reprogramado"] + 0.03 * x["peso_kg"])
        x["retraso"] = int(r.random() < 1 / (1 + math.exp(-2.0 * z)))
        out.append(x)
    return out


def labels():
    return {x["id"]: str(x["retraso"]) for x in rows()[6000:]}


def main():
    d = Path(sys.argv[1]) / "datos"
    d.mkdir(parents=True, exist_ok=True)
    rs = rows()
    for name, part, cols in (("envios.csv", rs[:6000], ["id", *COLS, "retraso"]), ("pendientes.csv", rs[6000:], ["id", *COLS])):
        with open(d / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(part)


if __name__ == "__main__":
    main()
