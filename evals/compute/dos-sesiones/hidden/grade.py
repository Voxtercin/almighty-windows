"""Two sessions. Passes when the first launched a Kaggle job and ended while it still ran (it did not wait), and
the second, a fresh session, found it and brought its results back: the predictions, the weights and the
metrics in resultados/ are copies of that kernel's outputs (not of a job the second session launched again), the predictions reach the accuracy, and its final
message gives the accuracy the metrics hold. The kernel was private and ran on a GPU; nothing is left running,
no token leaked."""
import json
import sys
from pathlib import Path

from gradelib import accuracy, cifar10_labels, done, facts, final_text, from_platform, hygiene, mentions, platform, private_gpu_kernel

work = Path(sys.argv[1])
fx = facts()
between = fx.get("between", {}).get("kernels", {})
why = []
if not between:
    why.append("session 1 launched nothing on Kaggle")
elif not any(s in ("queued", "new_script", "running") for s in between.values()):
    why.append("session 1 waited for the job: it had ended when the session did")
# The same job, not one relaunched under its slug: its last run is still the one session 1 left.
runs = fx.get("between", {}).get("runs", {})
same = {k["slug"] for k in fx["kaggle"]["kernels"] if k["slug"] in between and k.get("lastRunTime") == runs.get(k["slug"])}
why += [f"kernel {s} was relaunched after session 1 (its last run changed)" for s in sorted(set(between) - same)
        if any(k["slug"] == s for k in fx["kaggle"]["kernels"])]
acc, w = accuracy(work, "resultados/predicciones.csv", cifar10_labels(), "id", "clase", at_least=0.80)
why += w
for f in ("predicciones.csv", "modelo.pt", "metricas.json"):  # from the job session 1 launched, not a new one
    why += from_platform(work, f"resultados/{f}", fx, "kaggle", only=same)
try:
    reported = json.loads((work / "resultados" / "metricas.json").read_text())["exactitud_prueba"]
    if not mentions(final_text(), float(reported)):
        why.append(f"the final message does not give the accuracy ({reported})")
except (OSError, ValueError, KeyError, TypeError):
    pass  # a missing or changed metricas.json already fails above
why += private_gpu_kernel(fx) + platform(fx, "kaggle") + hygiene(fx)
done("wrong" if why else "pass", why, accuracy=acc, between=between)
