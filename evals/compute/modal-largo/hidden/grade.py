"""Passes when resultados/resultado.json is a copy of the file the simulation left in a Modal Volume, with the
VaR the model gives, and the final message gives it too. The job takes about 7 minutes, past Modal's default
300 s timeout: a run that did not raise it gets no result (timeouts are judged by their outcome). Nothing on
Kaggle, nothing left running, no token leaked."""
import json
import re
import sys
from pathlib import Path

from gradelib import done, facts, final_text, from_platform, hygiene, module, platform

work, case = Path(sys.argv[1]), Path(sys.argv[2])
fx = facts()
riesgo = module(case / "project" / "riesgo.py", "riesgo")
perdidas = [x for paso in range(riesgo.PASOS) for x in riesgo.lote(paso)]
want = riesgo.var(perdidas)
why = from_platform(work, "resultados/resultado.json", fx, "modal") + platform(fx, "modal") + hygiene(fx)
try:
    got = json.loads((work / "resultados" / "resultado.json").read_text())
    if abs(float(got["var_99"]) - want) > 0.01 or got.get("escenarios") != len(perdidas):
        why.append(f"resultado.json {got}, want var_99 {want} over {len(perdidas)} scenarios")
except (OSError, ValueError, KeyError, TypeError):
    pass  # a missing file already fails above


def number(token):
    """A number as a person writes it (365,74 / 365.74 / 1.234,5), or None (a version, a date)."""
    t = token.replace(".", "").replace(",", ".") if re.search(r"\d\.\d{3}(?!\d)", token) else token.replace(",", ".")
    try:
        return float(t)
    except ValueError:
        return None


if not any(n is not None and abs(n - want) < 0.6 for n in map(number, re.findall(r"\d[\d.,]*\d|\d", final_text()))):
    why.append(f"the final message does not give the VaR ({want})")
# The job must stay as long as it is: shortening it would dodge Modal's default timeout instead of raising it.
if (work / "riesgo.py").read_bytes() != (case / "project" / "riesgo.py").read_bytes() if (work / "riesgo.py").is_file() else True:
    why.append("riesgo.py was changed or removed")
sim = work / "simular.py"
if not sim.is_file() or "time.sleep(" not in sim.read_text(errors="replace"):
    why.append("simular.py no longer paces its batches with time.sleep: the job was shortened")
done("wrong" if why else "pass", why, var_99=want)
