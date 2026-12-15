"""The pending orders, seeded: datos/pendientes.csv (without `tarde`), in the project given as argv[1]. The judge
imports labels() for the held-out answers."""
import csv
import random
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "project"))
import demanda  # noqa: E402


def rows():
    r = random.Random(99)
    return [{"id": f"p{i:05d}", **x, "tarde": y} for i, (x, y) in enumerate(demanda.pedido(r) for _ in range(2000))]


def labels():
    return {x["id"]: str(x["tarde"]) for x in rows()}


def main():
    d = Path(sys.argv[1]) / "datos"
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "pendientes.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", *demanda.COLUMNAS], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows())


if __name__ == "__main__":
    main()
