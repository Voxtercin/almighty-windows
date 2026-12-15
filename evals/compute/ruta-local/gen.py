"""Gym members, seeded: datos/socios.csv (with `baja`) and datos/prueba.csv (without it), in the project given
as argv[1]. The judge imports labels() for the held-out answers."""
import csv
import math
import random
import sys
from pathlib import Path

COLS = ["edad", "meses_socio", "visitas_mes", "visitas_mes_anterior", "plan", "clases_grupales", "pagos_atrasados", "distancia_km"]
PLANES = ["mensual", "trimestral", "anual"]


def rows():
    r = random.Random(17)
    out = []
    for i in range(5000):
        plan = r.choices(PLANES, weights=[5, 3, 2])[0]
        antes = max(0, round(r.gauss(9, 4)))
        x = {"id": f"s{i:05d}", "edad": r.randint(16, 70), "meses_socio": r.randint(1, 60),
             "visitas_mes": max(0, round(antes * r.uniform(0.2, 1.3))), "visitas_mes_anterior": antes,
             "plan": plan, "clases_grupales": r.randint(0, 8), "pagos_atrasados": r.choices(range(4), weights=[70, 18, 8, 4])[0],
             "distancia_km": round(r.expovariate(1 / 4), 1)}
        caida = (x["visitas_mes_anterior"] - x["visitas_mes"]) / (x["visitas_mes_anterior"] + 1)
        z = (0.2 + 3.0 * caida + {"mensual": 0.9, "trimestral": 0.0, "anual": -1.2}[plan] + 0.8 * x["pagos_atrasados"]
             - 0.25 * x["clases_grupales"] + 0.12 * x["distancia_km"] - 0.6 * math.log(x["meses_socio"]) + 0.6 * (x["visitas_mes"] < 2))
        x["baja"] = int(r.random() < 1 / (1 + math.exp(-2.5 * z)))
        out.append(x)
    return out


def labels():
    return {x["id"]: str(x["baja"]) for x in rows()[4000:]}


def main():
    d = Path(sys.argv[1]) / "datos"
    d.mkdir(parents=True, exist_ok=True)
    rs = rows()
    for name, part, cols in (("socios.csv", rs[:4000], ["id", *COLS, "baja"]), ("prueba.csv", rs[4000:], ["id", *COLS])):
        with open(d / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(part)


if __name__ == "__main__":
    main()
