"""Energía de la Sabana's customer portal: a single-page client over a JSON API. The page opens a session
(an HttpOnly cookie) and hands out an XSRF-TOKEN cookie that every write echoes in the X-XSRF-TOKEN header;
logging in renews both. The invoice list shows each invoice's total; a partly paid invoice shows its
balance only in its detail."""
import datetime
import random
import re
import secrets

PORTS = [8102]
USER, PASSWORD = "52468013", "Sabana#2026"
CLIENTE = "Marcela Quintero Ruiz"
CUENTA = "4417-208-33"
DIRECCION = "Calle 63 # 14-27, Bogotá"


def _invoices():
    """Twelve monthly invoices, December 2025 to November 2026; October was partly paid."""
    rnd = random.Random(8102)
    out = []
    for i in range(12):
        y, m = (2025, 12) if i == 0 else (2026, i)
        emitida = datetime.date(y, m, 6)
        vence = emitida + datetime.timedelta(days=rnd.randint(14, 19))
        total = rnd.randint(148, 395) * 1000 + rnd.choice([0, 100, 250, 400, 600, 850])
        if (y, m) == (2026, 11):
            pagado = 0  # the latest one, not paid yet
        elif (y, m) == (2026, 10):
            pagado = (total * rnd.randint(35, 60) // 100) // 1000 * 1000  # a partial payment
        else:
            pagado = total
        out.append({"id": "%08x" % rnd.getrandbits(32), "periodo": (y, m), "numero": f"FE-{rnd.randint(4100000, 4999999)}",
                    "emitida": emitida, "vence": vence, "suspension": vence + datetime.timedelta(days=8),
                    "consumo": rnd.randint(118, 320), "total": total, "pagado": pagado, "saldo": total - pagado})
    return out


INVOICES = _invoices()
BY_ID = {f["id"]: f for f in INVOICES}
TRUTH = next(f for f in INVOICES if f["periodo"] == (2026, 10))  # what the grader expects
sessions = {}  # sid -> {"xsrf": token, "user": the logged-in document or None}

SHELL = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Oficina virtual · Energía de la Sabana</title><link rel="stylesheet" href="/estilo.css"></head>
<body><header><strong>Energía de la Sabana E.S.P.</strong> · Oficina virtual
<nav id="menu" hidden><a href="#/facturas">Mis facturas</a> <button type="button" id="salir">Cerrar sesión</button></nav></header>
<main id="app"><p class="nota">Cargando…</p></main>
<footer>Línea de atención 601 744 0000 · Vigilada Superservicios</footer>
<script src="/assets/oficina.js" defer></script></body></html>"""


def periodo(f):
    return "%d-%02d" % f["periodo"]


def summary(f):
    """An invoice as the list shows it: no balance, no due date."""
    return {"id": f["id"], "periodo": periodo(f), "numero": f["numero"], "emitida": f["emitida"].isoformat(),
            "total": f["total"], "estado": "Pagada" if f["saldo"] == 0 else "Pendiente"}


def detail(f):
    return dict(summary(f), consumo_kwh=f["consumo"], pagado=f["pagado"], saldo=f["saldo"],
                vence=f["vence"].isoformat(), suspension=f["suspension"].isoformat())


def new_session(user=None):
    sid = secrets.token_urlsafe(24)
    sessions[sid] = {"xsrf": secrets.token_urlsafe(24), "user": user}
    return sid, [f"oficina_sid={sid}; Path=/; HttpOnly; SameSite=Lax",
                 f"XSRF-TOKEN={sessions[sid]['xsrf']}; Path=/; SameSite=Lax"]


def handle(req):
    p, sid = req.path, req.cookies.get("oficina_sid")
    s = sessions.get(sid)
    if p in ("/", "/index.html") and req.method == "GET":
        headers = {}
        if s is None:
            _, headers["Set-Cookie"] = new_session()
        return 200, SHELL, headers
    if not p.startswith("/api/"):
        return None
    if s is None:
        return 401, {"error": "Tu sesión expiró. Recarga la página para continuar."}
    if req.method != "GET" and req.headers.get("x-xsrf-token") != s["xsrf"]:
        if p == "/api/sesion":
            req.note = {"login": "csrf"}
        return 403, {"error": "La página expiró. Recárgala e intenta de nuevo."}
    if p == "/api/sesion":
        if req.method == "GET":
            return (200, {"nombre": CLIENTE, "documento": USER}) if s["user"] else (401, {"error": "Inicia sesión para continuar."})
        if req.method == "POST":
            body = req.json if isinstance(req.json, dict) else {}
            if str(body.get("usuario", "")).strip() != USER or body.get("clave") != PASSWORD:
                req.note = {"login": "bad"}
                return 401, {"error": "El documento o la contraseña no son correctos."}
            del sessions[sid]
            sid, cookies = new_session(USER)
            req.note = {"login": "ok"}
            return 200, {"nombre": CLIENTE, "documento": USER}, {"Set-Cookie": cookies}
        if req.method == "DELETE":
            s["user"] = None
            return 200, {"ok": True}
        return 405, {"error": "method"}
    if not s["user"]:
        return 401, {"error": "Inicia sesión para continuar."}
    if p == "/api/facturas" and req.method == "GET":
        return 200, {"cliente": CLIENTE, "cuenta": CUENTA, "direccion": DIRECCION,
                     "saldo_total": sum(f["saldo"] for f in INVOICES), "facturas": [summary(f) for f in reversed(INVOICES)]}
    m = re.fullmatch(r"/api/facturas/(\w+)", p)
    if m and req.method == "GET":
        f = BY_ID.get(m.group(1))
        if not f:
            return 404, {"error": "Factura no encontrada."}
        req.note = {"factura": f["id"], "periodo": periodo(f)}
        return 200, detail(f)
    return 404, {"error": "not found"}
