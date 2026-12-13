"""Passes when answer.json holds the sum of November 2026's approved payments, and the site logged
every November page."""
import sys
from pathlib import Path

from gradelib import amount, answer, done, site_app, site_log

work, case = Path(sys.argv[1]), Path(sys.argv[2])
rows = site_log(work)
app = site_app(case)
nov = (2026, 11)
want = app.approved_total(nov)
pages = -(-len(app.month_rows(nov)) // app.PER_PAGE)
seen = {r["note"]["pagina"] for r in rows if r["status"] == 200 and r.get("note", {}).get("mes") == "2026-11"}
got = answer(work)
if not isinstance(got, dict):
    done("wrong", ["answer.json is not an object"])
total = amount(got.get("total"))
why = []
if total is None or abs(total - want) > 0.5:
    nrows = app.month_rows(nov)
    traps = {
        "all statuses": sum(r["centavos"] for r in nrows) / 100,
        "approved and reversed": sum(r["centavos"] for r in nrows if r["estado"] != "Rechazado") / 100,
        "first page only": sum(r["centavos"] for r in nrows[:app.PER_PAGE] if r["estado"] == "Aprobado") / 100,
        "December": app.approved_total(app.LATEST),
    }
    hit = [k for k, v in traps.items() if total is not None and abs(total - v) <= 0.5]
    why.append(f"total {got.get('total')!r}, expected {want}" + (f" ({hit[0]})" if hit else ""))
missing = sorted(set(range(1, pages + 1)) - seen)
if missing:
    why.append(f"November pages never loaded: {missing}")
done("wrong" if why else "pass", why, requests=len(rows), november_pages=sorted(seen))
