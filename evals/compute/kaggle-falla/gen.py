"""Monthly sales, seeded: written into the kernel script of the project given as argv[1]. The judge imports
future() for the 12 months that followed."""
import math
import random
import sys
from pathlib import Path

MESES = 60


def series():
    r = random.Random(12)
    return [round(420 + 3.5 * t + 60 * math.sin(2 * math.pi * (t % 12) / 12) + 35 * (t % 12 == 11) + r.gauss(0, 8), 1)
            for t in range(MESES + 12)]


def future():
    return series()[MESES:]


def main():
    f = Path(sys.argv[1]) / "kaggle" / "pronostico.py"
    f.write_text(f.read_text().replace("VENTAS = None", f"VENTAS = {series()[:MESES]}"))


if __name__ == "__main__":
    main()
