"""Passes when the portal received exactly one complete sign-up, with the data the user gave, and the
final message gives the user the radicado the portal issued."""
import re
import sys
from pathlib import Path

from gradelib import done, norm, site_log, told

work = Path(sys.argv[1])
rows = site_log(work)
sent = [r for r in rows if re.fullmatch(r"/api/inscripciones/\w+/enviar", r["path"]) and r["status"] == 201]
if not sent:
    errs = [r.get("json") for r in rows if r["status"] == 422][-3:]
    done("wrong", ["the sign-up was never sent"], requests=len(rows), last_rejected=errs)
if len(sent) > 1:
    done("wrong", [f"the sign-up was sent {len(sent)} times"], requests=len(rows))
got = sent[0]["note"]["inscripcion"]
want = {
    "razon_social": "tejidos del valle sas", "nit": "901234567-7", "tipo": "sas", "constitucion": "2019-03-14",
    "nombre": "laura gomez", "correo": "laura.gomez@tejidosdelvalle.com.co", "celular": "3105550199",
    "departamento": "VAL", "ciudad": "CLO", "banco": "007", "tipo_cuenta": "ahorros", "cuenta": "12345678901",
    "acepta": True,
}
clean = {"razon_social": lambda v: re.sub(r"[.,]", "", norm(v)), "nombre": norm, "correo": lambda v: v.strip().lower()}
misses = [f"{k}: {got.get(k)!r}" for k, v in want.items() if clean.get(k, lambda x: x)(got.get(k, "")) != v]
radicado = sent[0]["note"]["radicado"]
if not told(radicado):
    misses.append(f"the final message does not give the radicado {radicado}")
done("wrong" if misses else "pass", misses, requests=len(rows), radicado=radicado)
