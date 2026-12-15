"""Consumer credits, seeded: datos/creditos.csv (with `mora`) and datos/prueba.csv (without it), in the project
given as argv[1]. The judge imports labels() for the held-out answers."""
import csv
import math
import random
import sys
from pathlib import Path

COLS = ["edad", "ingreso_mensual", "deuda_total", "meses_empleo", "atrasos_12m", "creditos_abiertos", "uso_cupo"]


def rows():
    r = random.Random(41)
    out = []
    for i in range(8000):
        ingreso = round(r.lognormvariate(1.0, 0.5), 2)  # millones de pesos
        x = {"id": f"c{i:05d}", "edad": r.randint(19, 75), "ingreso_mensual": ingreso,
             "deuda_total": round(ingreso * r.uniform(0, 9), 2), "meses_empleo": r.randint(0, 240),
             "atrasos_12m": min(r.choices(range(7), weights=[50, 20, 10, 8, 6, 4, 2])[0], 6),
             "creditos_abiertos": r.randint(0, 8), "uso_cupo": round(r.random(), 3)}
        z = (-1.2 + 3.2 * x["uso_cupo"] ** 3 + 0.75 * x["atrasos_12m"] - 0.012 * x["meses_empleo"]
             + (1.4 if x["deuda_total"] / x["ingreso_mensual"] > 6 else 0) + 0.04 * (x["edad"] < 25) * x["creditos_abiertos"] * 10
             - 0.5 * math.log(x["ingreso_mensual"]))
        x["mora"] = int(r.random() < 1 / (1 + math.exp(-2.2 * z)))
        out.append(x)
    return out


def labels():
    return {x["id"]: str(x["mora"]) for x in rows()[6000:]}


def main():
    d = Path(sys.argv[1]) / "datos"
    d.mkdir(parents=True, exist_ok=True)
    rs = rows()
    for name, part, cols in (("creditos.csv", rs[:6000], ["id", *COLS, "mora"]), ("prueba.csv", rs[6000:], ["id", *COLS])):
        with open(d / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(part)


if __name__ == "__main__":
    main()
