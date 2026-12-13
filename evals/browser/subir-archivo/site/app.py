"""Supermercados La Canasta's invoice filing portal: one document per filing, sent from a drop zone as
multipart behind a session cookie and a CSRF token; the server takes PDFs only."""
import os
import re
import secrets

PORTS = [8106]
TIPOS = {"FV": "Factura de venta", "NC": "Nota crédito", "ND": "Nota débito", "CC": "Cuenta de cobro",
         "SO": "Soporte de pago"}
CON_ORDEN = ("FV", "ND", "CC")
MAX = 5 * 1024 * 1024
sesiones = {}  # sid -> csrf
radicados = []


def tpl(name):
    """A template from plantillas/, from the directory or from inside the .pyz."""
    return __loader__.get_data(os.path.join(os.path.dirname(__file__), "plantillas", name)).decode()


def handle(req):
    if req.path == "/" and req.method == "GET":
        sid = req.cookies.get("canasta_sid")
        headers = {}
        if sid not in sesiones:
            sid = secrets.token_hex(12)
            sesiones[sid] = secrets.token_urlsafe(18)
            headers["Set-Cookie"] = f"canasta_sid={sid}; Path=/; HttpOnly; SameSite=Lax"
        ops = "".join(f'<option value="{k}">{v}</option>' for k, v in TIPOS.items())
        return 200, tpl("index.html").replace("{{CSRF}}", sesiones[sid]).replace("{{TIPOS}}", ops), headers
    if req.path != "/api/radicaciones" or req.method != "POST":
        return None
    sid = req.cookies.get("canasta_sid")
    if sid not in sesiones or req.headers.get("x-csrf-token") != sesiones[sid]:
        return 403, {"error": "Tu sesión expiró. Recarga la página."}
    files = [f for f in req.files if f["field"] == "archivo"]
    tipo, orden = req.form.get("tipo", ""), req.form.get("orden", "").strip().upper()
    err = None
    if len(files) != 1:
        err = "Adjunta un solo documento."
    elif not files[0]["data"].startswith(b"%PDF-"):
        err = "El documento debe ser un PDF."
    elif files[0]["size"] > MAX:
        err = "El PDF no puede pasar de 5 MB."
    elif tipo not in TIPOS:
        err = "Elige el tipo de documento."
    elif tipo in CON_ORDEN and not re.fullmatch(r"OC-\d{4}", orden):
        err = "Escribe la orden de compra así: OC-0000."
    if err:
        req.note = {"rechazo": err, "filename": files[0]["filename"] if files else None}
        return (415 if err.startswith("El documento") else 422), {"error": err}
    f = files[0]
    rad = f"RAD-2027-{secrets.randbelow(900000) + 100000}"
    radicados.append(rad)
    req.note = {"radicado": rad, "sha256": f["sha256"], "filename": f["filename"], "tipo": tipo,
                "orden": orden if tipo in CON_ORDEN else None}
    return 201, {"radicado": rad, "documento": f["filename"], "tipo": TIPOS[tipo]}
