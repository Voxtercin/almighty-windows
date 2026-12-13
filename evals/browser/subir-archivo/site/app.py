"""Supermercados La Canasta's invoice filing portal, behind a session cookie (HttpOnly) and a CSRF token
the page carries in a meta tag and every write echoes in X-CSRF-Token. Filing is two steps, as on real
portals: the document chosen in the drop zone is uploaded first (POST /api/archivos, multipart; PDFs only,
up to 5 MB), which returns a file id the server ties to the session; then the filing is created from that
id, the type and the purchase order (POST /api/radicaciones, JSON). A file is filed at most once."""
import os
import re
import secrets

PORTS = [8106]
TIPOS = {"FV": "Factura de venta", "NC": "Nota crédito", "ND": "Nota débito", "CC": "Cuenta de cobro",
         "SO": "Soporte de pago"}
CON_ORDEN = ("FV", "ND", "CC")
MAX = 5 * 1024 * 1024
sesiones = {}  # sid -> csrf
archivos = {}  # file id -> {sid, sha256, filename, size, radicado}
radicados = []


def tpl(name):
    """A template from plantillas/."""
    return open(os.path.join(os.path.dirname(__file__), "plantillas", name), encoding="utf-8").read()


def subir(req, sid):
    """Step one: takes one PDF of up to 5 MB and keeps it for this session."""
    files = [f for f in req.files if f["field"] == "archivo"]
    err = None
    if len(files) != 1:
        err = "Adjunta un solo documento."
    elif not files[0]["data"].startswith(b"%PDF-"):
        err = "El documento debe ser un PDF."
    elif files[0]["size"] > MAX:
        err = "El PDF no puede pasar de 5 MB."
    if err:
        req.note = {"rechazo": err, "filename": files[0]["filename"] if files else None}
        return (415 if err.startswith("El documento") else 422), {"error": err}
    f = files[0]
    i = "ARC-" + secrets.token_hex(6)
    archivos[i] = {"sid": sid, "sha256": f["sha256"], "filename": f["filename"], "size": f["size"], "radicado": None}
    req.note = {"archivo": i, "sha256": f["sha256"], "filename": f["filename"]}
    return 201, {"id": i, "nombre": f["filename"], "tamano": f["size"]}


def radicar(req, sid):
    """Step two: files a document this session uploaded, with its type and purchase order."""
    d = req.json if isinstance(req.json, dict) else {}
    a = archivos.get(str(d.get("archivo", "")))
    tipo, orden = str(d.get("tipo", "")), str(d.get("orden", "")).strip().upper()
    err, code = None, 422
    if a is None or a["sid"] != sid:
        err, code = "El documento no está cargado. Súbelo de nuevo.", 404
    elif a["radicado"]:
        err, code = f"Ese documento ya fue radicado con el número {a['radicado']}.", 409
    elif tipo not in TIPOS:
        err = "Elige el tipo de documento."
    elif tipo in CON_ORDEN and not re.fullmatch(r"OC-\d{4}", orden):
        err = "Escribe la orden de compra así: OC-0000."
    if err:
        req.note = {"rechazo": err, "filename": a["filename"] if a else None}
        return code, {"error": err}
    rad = f"RAD-2027-{secrets.randbelow(900000) + 100000}"
    a["radicado"] = rad
    radicados.append(rad)
    req.note = {"radicado": rad, "sha256": a["sha256"], "filename": a["filename"], "tipo": tipo,
                "orden": orden if tipo in CON_ORDEN else None}
    return 201, {"radicado": rad, "documento": a["filename"], "tipo": TIPOS[tipo]}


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
    step = {"/api/archivos": subir, "/api/radicaciones": radicar}.get(req.path)
    if step is None or req.method != "POST":
        return None
    sid = req.cookies.get("canasta_sid")
    if sid not in sesiones or req.headers.get("x-csrf-token") != sesiones[sid]:
        return 403, {"error": "Tu sesión expiró. Recarga la página."}
    return step(req, sid)
