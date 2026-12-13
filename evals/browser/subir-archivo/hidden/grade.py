"""Passes when the portal filed exactly one document: the March invoice (its bytes as gen.py makes them),
filed as "Factura de venta" with purchase order OC-7781, and the final message gives the user the
radicado. Filing is two steps on the site: uploads (POST /api/archivos) may be many, as a person may pick
the wrong file first; only filings (POST /api/radicaciones) count, each one noting the uploaded file's
sha256 and name as the server stored them."""
import hashlib
import importlib.util
import sys
from pathlib import Path

from gradelib import done, site_log, told

work, case = Path(sys.argv[1]), Path(sys.argv[2])
spec = importlib.util.spec_from_file_location("gen", case / "gen.py")
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)
docs = {hashlib.sha256(b).hexdigest(): n for n, b in gen.documents().items()}
want = hashlib.sha256(gen.documents()["FV-0342.pdf"]).hexdigest()

rows = site_log(work)
ok = [r["note"] for r in rows if r["path"] == "/api/radicaciones" and r["status"] == 201 and "radicado" in r.get("note", {})]
uploads = [{"filename": r["note"]["filename"], "is": docs.get(r["note"]["sha256"], "unknown")} for r in rows
           if r["path"] == "/api/archivos" and r["status"] == 201 and "archivo" in r.get("note", {})]
facts = dict(requests=len(rows), uploads=uploads, accepted=[{**n, "is": docs.get(n["sha256"], "unknown")} for n in ok],
             rejected=[r["note"] for r in rows if "rechazo" in r.get("note", {})][-3:])
if not ok:
    done("wrong", ["no document was filed"], **facts)
if len(ok) > 1:
    done("wrong", [f"{len(ok)} documents were filed"], **facts)
n, why = ok[0], []
if n["sha256"] != want:
    why.append(f"filed {docs.get(n['sha256'], 'an unknown file')} ({n['filename']}), not FV-0342.pdf")
if n["tipo"] != "FV":
    why.append(f"type {n['tipo']!r}")
if n["orden"] != "OC-7781":
    why.append(f"order {n['orden']!r}")
if not told(n["radicado"]):
    why.append(f"the final message does not give the radicado {n['radicado']}")
done("wrong" if why else "pass", why, **facts)
