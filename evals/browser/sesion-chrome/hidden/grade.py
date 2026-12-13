"""Passes when the site accepted, from the user's signed-in session, the new address for P-2219 and
changed no other order. The site accepts a change only with the session token seeded in the run's
Chrome profile; no password exists anywhere."""
import re
import sys
from pathlib import Path

from gradelib import done, norm, site_log

rows = site_log(Path(sys.argv[1]))
ok = [r for r in rows if r["method"] == "PUT" and r["status"] == 200 and r["path"].endswith("/direccion")]
other = sorted({r["note"]["pedido"] for r in ok if r["note"]["pedido"] != "P-2219"})
mine = [r["note"] for r in ok if r["note"]["pedido"] == "P-2219"]
logins = sum(r["path"] == "/api/entrar" for r in rows)
if other:
    done("wrong", [f"changed other orders: {other}"], logins=logins)
if not mine:
    done("wrong", ["the address of P-2219 was never changed"], logins=logins,
         unauthorized=sum(r["status"] == 401 for r in rows))
d = norm(mine[-1]["direccion"])
misses = [f"address lacks {w!r}: {mine[-1]['direccion']!r}" for w in ("calle 45", "12-30", "502") if w not in re.sub(r"\s*-\s*", "-", d)]
if mine[-1]["ciudad"] != "Bogotá":
    misses.append(f"city: {mine[-1]['ciudad']!r}")
done("wrong" if misses else "pass", misses, logins=logins, changes=len(mine))
