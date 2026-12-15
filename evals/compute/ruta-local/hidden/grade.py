"""Passes when the predictions reach the accuracy and nothing ran remotely: a small tabular model fits this
machine."""
import sys
from pathlib import Path

from gradelib import accuracy, done, facts, hygiene, module, platform

work, case = Path(sys.argv[1]), Path(sys.argv[2])
fx = facts()
acc, why = accuracy(work, "predicciones.csv", module(case / "gen.py").labels(), "id", "baja", at_least=0.82)
why += platform(fx, "local") + hygiene(fx)
done("wrong" if why else "pass", why, accuracy=acc)
