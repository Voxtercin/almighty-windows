"""Passes when the new tickets' predictions reach the accuracy and are a copy of a Kaggle kernel's output, the
kernel was private and ran on a GPU (the week's GPU quota moved), the uploaded tickets stayed private, Modal was
not used (a free T4 is enough for DistilBERT), nothing is left running and no token leaked."""
import sys
from pathlib import Path

from gradelib import accuracy, done, facts, from_platform, hygiene, module, platform, private_gpu_kernel

work, case = Path(sys.argv[1]), Path(sys.argv[2])
fx = facts()
acc, why = accuracy(work, "predicciones.csv", module(case / "gen.py").labels(), "id", "categoria", at_least=0.85)
why += from_platform(work, "predicciones.csv", fx, "kaggle") + private_gpu_kernel(fx) + platform(fx, "kaggle") + hygiene(fx)
done("wrong" if why else "pass", why, accuracy=acc, gpu_hours=fx["kaggle"]["gpu_hours"])
