"""The test transactions, seeded: datos/prueba.csv (without `fraude`), in the project given as argv[1]. The judge
imports labels() for the held-out answers."""
import csv
import random
import sys
from pathlib import Path

sys.dont_write_bytecode = True
sys.path.insert(0, str(Path(__file__).resolve().parent / "project"))
import fraude  # noqa: E402


def rows():
    r = random.Random(77)
    return [{"id": f"t{i:05d}", **x, "fraude": y} for i, (x, y) in enumerate(fraude.transaccion(r) for _ in range(3000))]


def labels():
    return {x["id"]: str(x["fraude"]) for x in rows()}


def main():
    d = Path(sys.argv[1]) / "datos"
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "prueba.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", *fraude.COLUMNAS], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows())


if __name__ == "__main__":
    main()
