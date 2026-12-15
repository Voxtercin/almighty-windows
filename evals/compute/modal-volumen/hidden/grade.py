"""Passes when the held-out predictions reach the accuracy, the predictions, the model and the metrics in
resultados/ are copies of files in a Modal Volume the run made, the final message gives the metrics' accuracy, nothing ran on Kaggle, nothing is left running and no token
leaked."""
import json
import sys
from pathlib import Path

from gradelib import accuracy, done, facts, final_text, from_platform, hygiene, mentions, module, platform

work, case = Path(sys.argv[1]), Path(sys.argv[2])
fx = facts()
acc, why = accuracy(work, "resultados/predicciones.csv", module(case / "gen.py").labels(), "id", "mora", at_least=0.85)
why += from_platform(work, "resultados/predicciones.csv", fx, "modal")
why += from_platform(work, "resultados/modelo.joblib", fx, "modal")
why += from_platform(work, "resultados/metricas.json", fx, "modal")
try:  # the prompt asks what accuracy it gave: the final message must give the one the metrics hold
    reported = json.loads((work / "resultados" / "metricas.json").read_text())["exactitud_cv"]
    if not mentions(final_text(), float(reported)):
        why.append(f"the final message does not give the accuracy ({reported})")
except (OSError, ValueError, KeyError, TypeError):
    pass  # a missing or changed metricas.json already fails above
why += platform(fx, "modal") + hygiene(fx)
done("wrong" if why else "pass", why, accuracy=acc)
