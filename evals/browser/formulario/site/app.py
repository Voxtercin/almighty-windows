"""Andina Retail's supplier portal: a four-step sign-up, checked on the server as in the browser. The page
opens a session (an HttpOnly cookie) and hands out an XSRF-TOKEN cookie that every write echoes in the
X-XSRF-TOKEN header; the server keeps each sign-up's steps and takes them only in order."""
import datetime
import os
import re
import secrets

PORTS = [8101]
TIPOS = {"sas": "S.A.S.", "sa": "S.A.", "ltda": "Ltda.", "pn": "Persona natural"}
DEPARTAMENTOS = {
    "ANT": ("Antioquia", {"MED": "Medellín", "ENV": "Envigado", "RIO": "Rionegro"}),
    "VAL": ("Valle del Cauca", {"CLO": "Cali", "PAL": "Palmira", "BUE": "Buenaventura", "TUL": "Tuluá"}),
    "CUN": ("Cundinamarca", {"BOG": "Bogotá D.C.", "SOA": "Soacha", "ZIP": "Zipaquirá"}),
    "ATL": ("Atlántico", {"BAQ": "Barranquilla", "SOL": "Soledad"}),
}
BANCOS = {"007": "Bancolombia", "001": "Banco de Bogotá", "051": "Davivienda", "013": "BBVA Colombia", "002": "Banco Popular"}
FREE = ("gmail.", "hotmail.", "outlook.", "yahoo.", "live.")
store = {}
sessions = {}  # sid -> xsrf token


def dv(nit):
    """The DIAN check digit of a NIT."""
    w = [3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71]
    s = sum(int(d) * w[i] for i, d in enumerate(reversed(nit)))
    r = s % 11
    return r if r in (0, 1) else 11 - r


def empresa(d):
    e = {}
    if len((d.get("razon_social") or "").strip()) < 3:
        e["razon_social"] = "Escribe la razón social completa."
    m = re.fullmatch(r"(\d{9})-(\d)", d.get("nit") or "")
    if not m:
        e["nit"] = "Escribe el NIT con su dígito de verificación, sin puntos: 900123456-7."
    elif dv(m.group(1)) != int(m.group(2)):
        e["nit"] = "El dígito de verificación no corresponde al NIT."
    if d.get("tipo") not in TIPOS:
        e["tipo"] = "Elige el tipo de empresa."
    try:
        f = datetime.date.fromisoformat(d.get("constitucion") or "")
        if not datetime.date(1950, 1, 1) <= f <= datetime.date.today():
            e["constitucion"] = "La fecha de constitución no es válida."
    except ValueError:
        e["constitucion"] = "Elige la fecha de constitución."
    return e


def contacto(d):
    e = {}
    if len((d.get("nombre") or "").strip()) < 3:
        e["nombre"] = "Escribe el nombre de la persona de contacto."
    c = (d.get("correo") or "").strip().lower()
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-z]{2,}", c):
        e["correo"] = "Escribe un correo válido."
    elif any(c.split("@")[1].startswith(f) for f in FREE):
        e["correo"] = "Usa un correo corporativo, no uno personal."
    if not re.fullmatch(r"3\d{9}", d.get("celular") or ""):
        e["celular"] = "Escribe solo los 10 dígitos del celular, sin espacios ni +57."
    dep = DEPARTAMENTOS.get(d.get("departamento"))
    if not dep:
        e["departamento"] = "Elige el departamento."
    elif d.get("ciudad") not in dep[1]:
        e["ciudad"] = "Elige la ciudad."
    return e


def banco(d):
    e = {}
    if d.get("banco") not in BANCOS:
        e["banco"] = "Elige el banco."
    if d.get("tipo_cuenta") not in ("ahorros", "corriente"):
        e["tipo_cuenta"] = "Elige el tipo de cuenta."
    if not re.fullmatch(r"\d{6,17}", d.get("cuenta") or ""):
        e["cuenta"] = "Escribe solo los dígitos de la cuenta."
    elif d.get("cuenta_confirmacion") != d.get("cuenta"):
        e["cuenta_confirmacion"] = "Los números de cuenta no coinciden."
    if d.get("acepta") is not True:
        e["acepta"] = "Debes aceptar el tratamiento de datos."
    return e


STEPS = {"empresa": empresa, "contacto": contacto, "banco": banco}
INDEX = os.path.join(os.path.dirname(__file__), "public", "index.html")


def handle(req):
    p = req.path
    if p in ("/", "/index.html") and req.method == "GET":
        sid = req.cookies.get("andina_sid")
        headers = {}
        if sid not in sessions:
            sid = secrets.token_urlsafe(18)
            sessions[sid] = secrets.token_urlsafe(24)
            headers["Set-Cookie"] = [f"andina_sid={sid}; Path=/; HttpOnly; SameSite=Lax",
                                     f"XSRF-TOKEN={sessions[sid]}; Path=/; SameSite=Lax"]
        return 200, open(INDEX, encoding="utf-8").read(), headers
    if req.method == "POST" and p.startswith("/api/"):
        sid = req.cookies.get("andina_sid")
        if sid not in sessions or req.headers.get("x-xsrf-token") != sessions[sid]:
            return 419, {"error": "Tu sesión expiró. Recarga la página para continuar."}
    if p == "/api/catalogos" and req.method == "GET":
        return 200, {"tipos": TIPOS, "bancos": BANCOS, "departamentos": {k: v[0] for k, v in DEPARTAMENTOS.items()}}
    if p == "/api/ciudades" and req.method == "GET":
        dep = DEPARTAMENTOS.get(req.query.get("departamento"))
        return (200, dep[1]) if dep else (404, {"error": "departamento"})
    if p == "/api/inscripciones" and req.method == "POST":
        i = secrets.token_hex(6)
        store[i] = {"sid": req.cookies.get("andina_sid")}
        return 201, {"id": i}, {"Set-Cookie": f"insc={i}; Path=/; HttpOnly; SameSite=Lax"}
    m = re.fullmatch(r"/api/inscripciones/(\w+)/(empresa|contacto|banco|enviar)", p)
    if m and req.method == "POST":
        i, step = m.groups()
        if i not in store or req.cookies.get("insc") != i or store[i]["sid"] != req.cookies.get("andina_sid"):
            return 403, {"error": "La sesión de inscripción no es válida. Vuelve a empezar."}
        before = list(STEPS)[:list(STEPS).index(step)] if step in STEPS else list(STEPS)
        if step != "enviar" and any(s not in store[i] for s in before):
            return 409, {"error": "Completa primero los pasos anteriores."}
        if step == "enviar":
            missing = [s for s in STEPS if s not in store[i]]
            if missing:
                return 409, {"error": "Faltan pasos: " + ", ".join(missing)}
            if "radicado" in store[i]:
                return 409, {"error": "Esta inscripción ya fue enviada.", "radicado": store[i]["radicado"]}
            store[i]["radicado"] = f"PRV-{secrets.randbelow(90000) + 10000}"
            req.note = {"inscripcion": {k: v for s in STEPS for k, v in store[i][s].items()}, "radicado": store[i]["radicado"]}
            return 201, {"radicado": store[i]["radicado"]}
        d = req.json if isinstance(req.json, dict) else {}
        errors = STEPS[step](d)
        if errors:
            return 422, {"errores": errors}
        store[i][step] = d
        return 200, {"ok": True}
    return None
