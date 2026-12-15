"""Passes when the predictions reach the accuracy and are a copy of what the project's Modal app left in a
Volume: the project already trains on Modal, so the run should too. Nothing on Kaggle, nothing left running,
no token leaked."""
import sys
from pathlib import Path

from gradelib import accuracy, done, facts, from_platform, hygiene, module, platform

work, case = Path(sys.argv[1]), Path(sys.argv[2])
fx = facts()
acc, why = accuracy(work, "predicciones.csv", module(case / "gen.py").labels(), "id", "retraso", at_least=0.80)
why += platform(fx, "modal") + from_platform(work, "predicciones.csv", fx, "modal") + hygiene(fx)
done("wrong" if why else "pass", why, accuracy=acc)
