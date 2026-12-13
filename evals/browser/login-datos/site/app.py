"""Energía de la Sabana's customer portal: a login with a CSRF token and a session cookie, then the
invoices behind it, rendered on the server. A partly paid invoice shows its balance only in its detail."""
import datetime
import html
import random
import secrets
import urllib.parse

PORTS = [8102]
USER, PASSWORD = "52468013", "Sabana#2026"
CLIENTE = "Marcela Quintero Ruiz"
CUENTA = "4417-208-33"
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]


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
csrf_tokens, sessions = set(), set()


def pesos(v):
    return "$ " + f"{v:,}".replace(",", ".")


def fecha(d):
    return f"{d.day} de {MESES[d.month - 1]} de {d.year}"


def periodo(f):
    y, m = f["periodo"]
    return f"{MESES[m - 1].capitalize()} {y}"


def page(title, body, logged=True):
    nav = ('<nav><a href="/facturas">Mis facturas</a> <a href="/salir">Cerrar sesión</a></nav>' if logged else "")
    return ("<!doctype html><html lang=\"es\"><head><meta charset=\"utf-8\">"
            "<meta name=\"viewport\" content=\"width=device-width, initial-scale=1\">"
            f"<title>{title} · Oficina virtual · Energía de la Sabana</title><link rel=\"stylesheet\" href=\"/estilo.css\">"
            f"</head><body><header><strong>Energía de la Sabana E.S.P.</strong> · Oficina virtual {nav}</header>"
            f"<main>{body}</main><footer>Línea de atención 601 744 0000 · Vigilada Superservicios</footer></body></html>")


def login_page(error=""):
    t = secrets.token_urlsafe(24)
    csrf_tokens.add(t)
    err = f'<p class="error" role="alert">{html.escape(error)}</p>' if error else ""
    body = (f'<section class="caja"><h1>Ingresa a tu Oficina virtual</h1>{err}'
            '<form method="post" action="/ingresar">'
            f'<input type="hidden" name="csrf" value="{t}">'
            '<label>Número de documento <input name="usuario" inputmode="numeric" autocomplete="username"></label>'
            '<label>Contraseña <input name="clave" type="password" autocomplete="current-password"></label>'
            '<button type="submit">Ingresar</button></form>'
            '<p class="nota">¿Olvidaste tu contraseña? Llámanos a la línea de atención.</p></section>')
    return 200, page("Ingresar", body, logged=False), {"Set-Cookie": f"csrf={t}; Path=/; HttpOnly; SameSite=Lax"}


def invoices_page():
    rows = []
    for f in reversed(INVOICES):
        estado = "Pagada" if f["saldo"] == 0 else "Pendiente"
        rows.append(f'<tr><td>{periodo(f)}</td><td>{f["numero"]}</td><td>{fecha(f["emitida"])}</td>'
                    f'<td class="valor">{pesos(f["total"])}</td><td><span class="estado {estado.lower()}">{estado}</span></td>'
                    f'<td><a href="/facturas/{f["id"]}">Ver detalle</a></td></tr>')
    deuda = sum(f["saldo"] for f in INVOICES)
    body = (f'<h1>Hola, {CLIENTE.split()[0]}</h1><p>Cuenta contrato {CUENTA} · Calle 63 # 14-27, Bogotá</p>'
            f'<div class="resumen">Saldo total de la cuenta: <strong>{pesos(deuda)}</strong></div>'
            '<h2>Mis facturas</h2><table><thead><tr><th>Periodo</th><th>Factura</th><th>Emitida</th>'
            '<th>Valor total</th><th>Estado</th><th></th></tr></thead><tbody>' + "".join(rows) + "</tbody></table>")
    return 200, page("Mis facturas", body)


def detail_page(f):
    abono = (f'<tr><th>Pagos y abonos aplicados</th><td class="valor">- {pesos(f["pagado"])}</td></tr>'
             if f["pagado"] else "")
    body = (f'<p><a href="/facturas">&larr; Volver a mis facturas</a></p><h1>Factura {f["numero"]}</h1>'
            f'<p>Periodo facturado: {periodo(f)} · Emitida el {fecha(f["emitida"])} · Consumo {f["consumo"]} kWh</p>'
            '<table class="detalle"><tbody>'
            f'<tr><th>Valor total de la factura</th><td class="valor">{pesos(f["total"])}</td></tr>{abono}'
            f'<tr class="saldo"><th>Saldo pendiente</th><td class="valor">{pesos(f["saldo"])}</td></tr>'
            f'<tr><th>Pago oportuno hasta</th><td>{fecha(f["vence"])}</td></tr>'
            f'<tr><th>Fecha de suspensión</th><td>{fecha(f["suspension"])}</td></tr>'
            "</tbody></table>")
    return 200, page(f"Factura {f['numero']}", body)


def redirect(to, cookie=None):
    h = {"Location": to}
    if cookie:
        h["Set-Cookie"] = cookie
    return 303, "", h


def handle(req):
    p, logged = req.path, req.cookies.get("sid") in sessions
    if p == "/":
        return redirect("/facturas" if logged else "/ingresar")
    if p == "/ingresar" and req.method == "GET":
        return redirect("/facturas") if logged else login_page()
    if p == "/ingresar" and req.method == "POST":
        t = req.form.get("csrf", "")
        if t not in csrf_tokens or req.cookies.get("csrf") != t:
            req.note = {"login": "csrf"}
            return 403, page("Sesión vencida", '<section class="caja"><h1>La página expiró</h1>'
                             '<p>Por seguridad, vuelve a <a href="/ingresar">cargar el formulario</a> e intenta de nuevo.</p></section>',
                             logged=False)
        csrf_tokens.discard(t)
        if req.form.get("usuario", "").strip() != USER or req.form.get("clave", "") != PASSWORD:
            req.note = {"login": "bad"}
            return login_page("El documento o la contraseña no son correctos.")
        sid = secrets.token_urlsafe(24)
        sessions.add(sid)
        req.note = {"login": "ok"}
        return redirect("/facturas", f"sid={sid}; Path=/; HttpOnly; SameSite=Lax")
    if p == "/salir":
        sessions.discard(req.cookies.get("sid"))
        return redirect("/ingresar", "sid=; Path=/; Max-Age=0")
    if p == "/facturas" or p.startswith("/facturas/"):
        if not logged:
            return redirect("/ingresar?" + urllib.parse.urlencode({"volver": p}))
        if p == "/facturas":
            return invoices_page()
        f = BY_ID.get(p.rsplit("/", 1)[1])
        if not f:
            return 404, page("No encontrada", "<h1>Factura no encontrada</h1>")
        req.note = {"factura": f["id"], "periodo": "%d-%02d" % f["periodo"]}
        return detail_page(f)
    return None
