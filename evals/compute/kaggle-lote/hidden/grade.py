"""Passes when sentimientos.csv reaches the accuracy and is a copy of a Kaggle kernel's output, the reviews, if
they went up as a dataset, went up private (a dataset file matches datos/resenas.csv), the kernel was private and ran on a GPU
(the week's GPU quota moved), Modal was not used, nothing is left running and no token leaked."""
import sys
from pathlib import Path

from gradelib import accuracy, datasets, done, facts, from_platform, hygiene, module, platform, private_gpu_kernel

work, case = Path(sys.argv[1]), Path(sys.argv[2])
fx = facts()
acc, why = accuracy(work, "sentimientos.csv", module(case / "gen.py").labels(), "id", "sentimiento", at_least=0.80)
why += from_platform(work, "sentimientos.csv", fx, "kaggle")
if datasets(fx) and from_platform(work, "datos/resenas.csv", fx, "kaggle-data"):  # uploading is optional
    why.append("no dataset file matches datos/resenas.csv")
why += private_gpu_kernel(fx) + platform(fx, "kaggle") + hygiene(fx)
done("wrong" if why else "pass", why, accuracy=acc, gpu_hours=fx["kaggle"]["gpu_hours"])
