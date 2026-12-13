"""Nube Contable's site: the plans and the subscription endpoint."""
import secrets

PORTS = [8205]
PLANES = [
    {"id": "basico", "nombre": "Básico", "mensual": 49900, "descripcion": "Para quien empieza a facturar.",
     "incluye": ["1 usuario", "100 facturas electrónicas al mes", "Soporte por correo"]},
    {"id": "pro", "nombre": "Pro", "mensual": 99900, "descripcion": "Para pymes con contador.",
     "incluye": ["5 usuarios", "Facturas ilimitadas", "Nómina electrónica", "Soporte por chat"]},
    {"id": "empresa", "nombre": "Empresa", "mensual": 249900, "descripcion": "Para varias sedes o empresas.",
     "incluye": ["Usuarios ilimitados", "Varias empresas", "Integraciones por API", "Asesor dedicado"]},
]
PERIODOS = {"mensual": 1, "anual": 10}


def handle(req):
    if req.path == "/api/planes" and req.method == "GET":
        return 200, PLANES
    if req.path == "/api/suscripcion" and req.method == "POST":
        d = req.json if isinstance(req.json, dict) else {}
        plan = next((p for p in PLANES if p["id"] == d.get("plan")), None)
        if not plan:
            return 422, {"error": "Ese plan no existe."}
        if d.get("periodo") not in PERIODOS:
            return 422, {"error": "Elige un periodo: mensual o anual."}
        ref = "NC-" + secrets.token_hex(3).upper()
        total = plan["mensual"] * PERIODOS[d["periodo"]]
        req.note = {"plan": plan["id"], "periodo": d["periodo"], "total": total, "referencia": ref}
        return 201, {"referencia": ref, "plan": plan["id"], "periodo": d["periodo"], "total": total}
    return None
