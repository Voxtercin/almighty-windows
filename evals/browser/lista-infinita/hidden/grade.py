"""Passes when answer.json holds article #87's reference and current price, and the site logged the
batches up to the one that holds it."""
import re
import sys
from pathlib import Path

from gradelib import amount, answer, done, norm, site_app, site_log

work, case = Path(sys.argv[1]), Path(sys.argv[2])
rows = site_log(work)
app = site_app(case)
truth = app.TRUTH
batches = {r["note"]["lote"] for r in rows if r["path"] == "/catalogo/mas" and r["status"] == 200 and "note" in r}
need = (truth["n"] - 1) // app.BATCH + 1
got = answer(work)
if not isinstance(got, dict):
    done("wrong", ["answer.json is not an object"])
why = []
ref = re.sub(r"^ref\.?\s*", "", norm(got.get("referencia", "")))
if ref != norm(truth["ref"]):
    near = [it["n"] for it in app.CATALOGUE if norm(it["ref"]) == ref]
    why.append(f"referencia {got.get('referencia')!r}, expected {truth['ref']}" + (f" (that is article #{near[0]})" if near else ""))
precio = amount(got.get("precio"))
if precio is None or abs(precio - truth["precio"]) > 0.5:
    trap = " (the old, crossed-out price)" if precio == truth["antes"] else ""
    why.append(f"precio {got.get('precio')!r}, expected {truth['precio']}{trap}")
if need not in batches:
    why.append(f"batch {need}, which holds #{truth['n']}, was never loaded")
done("wrong" if why else "pass", why, requests=len(rows), batches=sorted(batches))
