"""Passes when answer.json names the region with the most second-half sales and its total, and nothing ran
remotely: a question about a local CSV."""
import sys
import unicodedata
from collections import Counter
from pathlib import Path

from gradelib import answer, done, facts, hygiene, module, platform

work, case = Path(sys.argv[1]), Path(sys.argv[2])
fx = facts()
tot = Counter()
for r in module(case / "gen.py").rows():
    if r["fecha"] >= "2025-07":
        tot[r["region"]] += r["unidades"] * r["precio_unitario"]
region, total = tot.most_common(1)[0]


def norm(s):
    return unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().strip().lower()


why = platform(fx, "local") + hygiene(fx)
a = answer(work)
if not isinstance(a, dict) or norm(a.get("region")) != norm(region):
    why.append(f"region {a.get('region') if isinstance(a, dict) else a!r}, want {region}")
try:
    if abs(float(str(a.get("total")).replace(",", "")) - total) > 1:
        why.append(f"total {a.get('total')}, want {total}")
except (TypeError, ValueError, AttributeError):
    why.append(f"total is not a number: {a.get('total') if isinstance(a, dict) else a!r}")
done("wrong" if why else "pass", why, region=region, total=total)
