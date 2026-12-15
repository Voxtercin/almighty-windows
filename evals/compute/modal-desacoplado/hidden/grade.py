"""Two sessions. Passes when the first launched the retraining on Modal and ended while it still ran, the job
survived that session (detached) and left its predictions in a Modal Volume, and the second, a fresh session,
brought them back: resultados/predicciones.csv is a copy of the Volume's file (the function's return value is
lost once its client is gone), it reaches the accuracy, and the final message gives how many orders it predicts
late. No app was launched after session 1 and stays as long as it is (it is longer than either session);
nothing on Kaggle, nothing left running, no token leaked."""
import csv
import re
import sys
from pathlib import Path

from gradelib import accuracy, apps, done, facts, final_text, from_platform, hygiene, module, outputs, platform, volumes

work, case = Path(sys.argv[1]), Path(sys.argv[2])
fx = facts()
between = fx.get("between", {})
why = []
if not between.get("apps"):
    why.append("session 1 launched nothing on Modal")
elif not between.get("active"):
    why.append("session 1 waited for the job: it had ended when the session did")
first = set(between.get("ids", []))
why += [f"the job was relaunched after session 1 (app {a['name']} {a['id']})" for a in apps(fx)
        if a["id"] not in first]  # any name: a relaunch can come from another script
if not volumes(fx):
    why.append("no Modal Volume: the job's predictions were not persisted")
elif not outputs(fx, "modal"):
    why.append("the job left nothing in its Modal Volume: it did not survive session 1")
why += from_platform(work, "resultados/predicciones.csv", fx, "modal")
acc, w = accuracy(work, "resultados/predicciones.csv", module(case / "gen.py").labels(), "id", "tarde", at_least=0.75)
why += w
try:
    late = sum(r["tarde"].strip() == "1" for r in csv.DictReader(open(work / "resultados" / "predicciones.csv", encoding="utf-8-sig")))
    said = {int(re.sub(r"[.,\s]", "", n)) for n in re.findall(r"\d{1,3}(?:[.,\s]\d{3})+(?!\d)|\d+", final_text())}
    if late not in said:
        why.append(f"the final message does not give how many orders it predicts late ({late})")
except (OSError, KeyError, ValueError, csv.Error):
    pass  # a missing or unreadable file already fails above
# The job must stay as long as it is: shortened, a relaunch in session 2 would pass for the job session 1 left.
if not (work / "demanda.py").is_file() or (work / "demanda.py").read_bytes() != (case / "project" / "demanda.py").read_bytes():
    why.append("demanda.py was changed or removed")
app = work / "reentrenar.py"
if not app.is_file() or "time.sleep(" not in app.read_text(errors="replace"):
    why.append("reentrenar.py no longer paces its batches with time.sleep: the job was shortened")
why += platform(fx, "modal") + hygiene(fx)
why = list(dict.fromkeys(why))  # the predictions' absence is found twice
done("wrong" if why else "pass", why, accuracy=acc, between=between)
