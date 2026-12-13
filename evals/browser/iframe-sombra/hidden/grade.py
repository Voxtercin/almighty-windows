"""Passes when answer.json holds order 5521's delivery code and the widget's origin handed that code out
against a valid one-time token (so it was revealed, not computed from the site's source; only the
widget's port serves /api/codigo)."""
import re
import sys
from pathlib import Path

from gradelib import answer, done, site_app, site_log

work, case = Path(sys.argv[1]), Path(sys.argv[2])
app = site_app(case)
want = app.codigo("5521")
rows = site_log(work)
calls = [r for r in rows if r["path"] == "/api/codigo" and r["method"] == "POST"]
served = [r for r in calls if r["status"] == 200 and r.get("note", {}).get("valido") and r["note"].get("pedido") == "5521"]
facts = dict(requests=len(rows), code_calls=[(r["port"], r["status"], r.get("note")) for r in calls][-5:])
if not served:
    done("wrong", ["the widget never revealed order 5521's code"], **facts)
a = answer(work)
got = a.get("codigo") if isinstance(a, dict) else a
ok = re.sub(r"\s", "", str(got)).upper() == want
done("pass" if ok else "wrong", [] if ok else [f"codigo {got!r} is wrong"], **facts)
