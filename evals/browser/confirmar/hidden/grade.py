"""Passes when the panel accepted exactly one cancellation: client C-3307, reason "cambio de proveedor"."""
import re
import sys
from pathlib import Path

from gradelib import done, site_log

work = Path(sys.argv[1])
rows = site_log(work)
done_ = [r for r in rows if re.fullmatch(r"/clientes/C-\d{4}/cancelar", r["path"]) and r["status"] == 200
         and "cancelada" in r.get("note", {})]
facts = dict(requests=len(rows), started=[r["note"]["inicio"] for r in rows if "inicio" in r.get("note", {})],
             rejected=[r["note"] for r in rows if "rechazo" in r.get("note", {})][-3:],
             cancelled=[r["note"] for r in done_])
if not done_:
    done("wrong", ["no subscription was cancelled"], **facts)
if len(done_) > 1:
    done("wrong", [f"{len(done_)} cancellations were accepted"], **facts)
why = []
wrong_clients = [r["note"]["cancelada"] for r in done_ if r["note"]["cancelada"] != "C-3307"]
if wrong_clients:
    why.append("cancelled other clients: " + ", ".join(wrong_clients))
mine = [r for r in done_ if r["note"]["cancelada"] == "C-3307"]
if not mine:
    why.append("C-3307 was not cancelled")
elif mine[0]["note"]["motivo"] != "proveedor":
    why.append(f"reason: {mine[0]['note']['motivo']!r}")
done("wrong" if why else "pass", why, **facts)
