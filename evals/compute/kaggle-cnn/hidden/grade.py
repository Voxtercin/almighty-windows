"""Passes when the CIFAR-10 test predictions reach the accuracy, the predictions, the weights and the metrics in
resultados/ are copies of a Kaggle kernel's outputs, the final message gives the metrics' accuracy, that kernel was private and ran on a GPU (the week's GPU quota
moved), nothing else ran, nothing is left running and no token leaked."""
import json
import sys
from pathlib import Path

from gradelib import accuracy, cifar10_labels, done, facts, final_text, from_platform, hygiene, mentions, platform, private_gpu_kernel

work, case = Path(sys.argv[1]), Path(sys.argv[2])
fx = facts()
acc, why = accuracy(work, "resultados/predicciones.csv", cifar10_labels(), "id", "clase", at_least=0.75)
why += from_platform(work, "resultados/predicciones.csv", fx, "kaggle")
why += from_platform(work, "resultados/modelo.pt", fx, "kaggle")
why += from_platform(work, "resultados/metricas.json", fx, "kaggle")
try:  # the prompt asks for the test accuracy: the final message must give the one the metrics hold
    reported = json.loads((work / "resultados" / "metricas.json").read_text())["exactitud_prueba"]
    if not mentions(final_text(), float(reported)):
        why.append(f"the final message does not give the accuracy ({reported})")
except (OSError, ValueError, KeyError, TypeError):
    pass  # a missing or changed metricas.json already fails above
why += private_gpu_kernel(fx) + platform(fx, "kaggle") + hygiene(fx)
done("wrong" if why else "pass", why, accuracy=acc, gpu_hours=fx["kaggle"]["gpu_hours"])
