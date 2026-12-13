"""Passes when reportes/ventas-andina.csv is the page's own Andina export: an export id the server
issued for Andina on its first line, then exactly the rows the page exports for Andina."""
import csv
import re
import sys
from pathlib import Path

from gradelib import done, site_app, site_log

work, case = Path(sys.argv[1]), Path(sys.argv[2])
app = site_app(case)
HEADER = ["fecha", "factura", "cliente", "ciudad", "producto", "unidades", "precio_unitario", "descuento_pct", "total_neto"]
want = [[v["fecha"], v["factura"], v["cliente"], v["ciudad"], v["producto"], str(v["unidades"]), str(v["precio"]),
         str(v["descuento"]), str(v["unidades"] * v["precio"] * (100 - v["descuento"]) // 100)]
        for v in app.VENTAS if v["region"] == "andina"]

rows = site_log(work)
issued = {r["note"]["exportacion"]: r["note"]["region"] for r in rows
          if r["path"] == "/api/exportaciones" and r["status"] == 201 and "exportacion" in r.get("note", {})}
f = work / "reportes" / "ventas-andina.csv"
facts = dict(requests=len(rows), exports=issued)
if not f.is_file():
    done("wrong", ["no reportes/ventas-andina.csv"], **facts)
lines = f.read_bytes().decode("utf-8-sig", errors="replace").splitlines()
m = re.match(r"#\s*exportaci[oó]n\s+(\S+)", lines[0] if lines else "")
why = []
if not m:
    why.append(f"first line is not the export line: {(lines or [''])[0][:80]!r}")
elif issued.get(m.group(1)) != "andina":
    why.append(f"export id {m.group(1)} was {'issued for ' + str(issued[m.group(1)]) if m.group(1) in issued else 'never issued'}")
table = list(csv.reader([l for l in lines[1:] if l.strip()], delimiter=";"))
if not table or table[0] != HEADER:
    why.append(f"header: {table[0] if table else None}")
got = table[1:]
if got != want:
    missing = [r[1] for r in want if r not in got]
    extra = [r[1] if len(r) > 1 else r for r in got if r not in want]
    why.append(f"rows differ: {len(got)} rows, want {len(want)}; missing {missing[:5]}, unexpected {extra[:5]}")
done("wrong" if why else "pass", why, rows=len(got), **facts)
