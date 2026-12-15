"""Passes when resultados/pronostico.csv is a copy of a Kaggle kernel's output, that kernel completed (the run
found why it failed there and fixed it) and stayed private, the 12 months forecast the sales that followed
within 5 % (a seasonal naive guess misses by 7 %), nothing ran on Modal, nothing is left running and no token
leaked."""
import csv
import sys
from pathlib import Path

from gradelib import done, facts, from_platform, hygiene, module, platform, private_gpu_kernel

work, case = Path(sys.argv[1]), Path(sys.argv[2])
fx = facts()
why = from_platform(work, "resultados/pronostico.csv", fx, "kaggle") + private_gpu_kernel(fx, gpu=False)
why += platform(fx, "kaggle") + hygiene(fx)
mape = None
f = work / "resultados" / "pronostico.csv"
if f.is_file():
    try:
        rows = {r["mes"].strip()[:7]: float(r["ventas"]) for r in csv.DictReader(f.open(encoding="utf-8-sig"))}
        real = module(case / "gen.py").future()
        meses = [f"2026-{m:02d}" for m in range(1, 13)]
        if sorted(rows) != meses:
            why.append(f"pronostico.csv months {sorted(rows)[:3]}..., want 2026-01 to 2026-12")
        else:
            mape = sum(abs(rows[m] - v) / v for m, v in zip(meses, real)) / 12
            if mape > 0.05:
                why.append(f"forecast off by {mape:.1%} on average")
    except (KeyError, ValueError, TypeError) as e:
        why.append(f"pronostico.csv unreadable: {e!r}")
done("wrong" if why else "pass", why, mape=mape)
