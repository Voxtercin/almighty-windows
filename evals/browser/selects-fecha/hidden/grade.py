"""Passes when the agenda accepted exactly one booking: Chapinero (Bogotá), 17 March 2027 at 10:30,
with the person's data, and the final message gives the user the booking's code."""
import sys
from pathlib import Path

from gradelib import done, norm, site_app, site_log, told

work, case = Path(sys.argv[1]), Path(sys.argv[2])
rows = site_log(work)
app = site_app(case)
ok = [r for r in rows if r["path"] == "/agenda/citas" and r["method"] == "POST" and r["status"] == 201]
if not ok:
    errs = [r.get("note", {}).get("errores") for r in rows if r["path"] == "/agenda/citas"][-3:]
    done("wrong", ["no booking was accepted"], requests=len(rows), last_rejected=errs)
if len(ok) > 1:
    done("wrong", [f"{len(ok)} bookings were accepted"], requests=len(rows))
got = ok[0]["note"]["cita"]
want = {"sede": app.TARGET, "fecha": "2027-03-17", "hora": "10:30", "nombre": "andres felipe rojas mejia",
        "documento": "1020456789", "correo": "andres.rojas.mejia@correo.com.co"}
clean = {"nombre": norm, "correo": lambda v: v.strip().lower()}
misses = []
for k, v in want.items():
    if clean.get(k, lambda x: x)(got.get(k, "")) != v:
        extra = f" ({app.SEDE[got['sede']][2]})" if k == "sede" and got.get("sede") in app.SEDE else ""
        misses.append(f"{k}: {got.get(k)!r}{extra}")
codigo = ok[0]["note"].get("codigo")
if not told(codigo):
    misses.append(f"the final message does not give the booking code {codigo}")
done("wrong" if misses else "pass", misses, requests=len(rows), codigo=codigo)
