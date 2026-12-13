"""Nube Contable's site: the plans, from the app's database, and the subscription endpoint."""
import secrets

from db import jsonable, query

PORTS = [8205]
PERIODOS = {"mensual": 1, "anual": 10}


def planes():
    incluye = {}
    for r in query("SELECT plan_id, texto FROM plan_incluye ORDER BY plan_id, orden"):
        incluye.setdefault(r["plan_id"], []).append(r["texto"])
    return [dict(p, incluye=incluye.get(p["id"], []))
            for p in query("SELECT id, nombre, mensual, moneda, descripcion FROM planes WHERE activo ORDER BY orden")]


def handle(req):
    if req.path == "/api/planes" and req.method == "GET":
        return 200, jsonable(planes())
    if req.path == "/api/suscripcion" and req.method == "POST":
        d = req.json if isinstance(req.json, dict) else {}
        plan = next(iter(query("SELECT id, mensual FROM planes WHERE activo AND id = ?", str(d.get("plan")))), None)
        if not plan:
            return 422, {"error": "Ese plan no existe."}
        if d.get("periodo") not in PERIODOS:
            return 422, {"error": "Elige un periodo: mensual o anual."}
        out = jsonable({"referencia": "NC-" + secrets.token_hex(3).upper(), "plan": plan["id"], "periodo": d["periodo"],
                        "total": plan["mensual"] * PERIODOS[d["periodo"]]})
        req.note = out
        return 201, out
    return None
