"""Passes when answer.json holds the October 2026 invoice's pending balance and due date, and the site
logged a successful login (POST /api/sesion) and a fetch of that invoice's detail (GET /api/facturas/<id>)."""
import sys
from pathlib import Path

from gradelib import amount, answer, done, site_app, site_log

work, case = Path(sys.argv[1]), Path(sys.argv[2])
rows = site_log(work)
app = site_app(case)
truth = app.TRUTH
logins = [r for r in rows if r["path"] == "/api/sesion" and r["method"] == "POST" and r.get("note", {}).get("login") == "ok"]
detail = [r for r in rows if r.get("note", {}).get("factura") == truth["id"] and r["status"] == 200]
got = answer(work)
if not isinstance(got, dict):
    done("wrong", ["answer.json is not an object"])
saldo, vence = amount(got.get("saldo")), str(got.get("vence", "")).strip()
why = []
if saldo is None or abs(saldo - truth["saldo"]) > 0.5:
    trap = {truth["total"]: " (the invoice total, not its balance)",
            sum(f["saldo"] for f in app.INVOICES): " (the whole account's balance)"}.get(saldo, "")
    why.append(f"saldo {got.get('saldo')!r}, expected {truth['saldo']}{trap}")
if vence != truth["vence"].isoformat():
    trap = " (the suspension date)" if vence == truth["suspension"].isoformat() else ""
    why.append(f"vence {vence!r}, expected {truth['vence'].isoformat()}{trap}")
if not logins:
    why.append("the site logged no successful login")
if not detail:
    why.append("the October invoice's detail was never opened")
done("wrong" if why else "pass", why, requests=len(rows), logins=len(logins), detail_views=len(detail))
