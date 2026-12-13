"""Envíos Rápidos del Sur's tracking page (first port) embeds the delivery widget from a second origin
(second port). The widget, a custom element with a closed shadow root, shows the delivery code only
with a one-time token that the page hands it by postMessage; tokens live in this process. Each origin
serves its own bundle: the page's /assets/rastreo-*.js, the widget's /assets/entrega-*.js."""
import hashlib
import hmac
import html
import os
import random
import re
import secrets
import time

PORTS = [8108, 8109]
ports = list(PORTS)
ALFABETO = "ACDEFHJKMNPRTUVWXY34679"
SECRETO = b"envios-rapidos-del-sur-2027"
sesiones = {}  # sid -> csrf
tokens = {}  # token -> {"pedido", "t", "usado"}


def setup(p):
    ports[:] = p


def origen(i):
    return f"http://127.0.0.1:{ports[i]}"


def codigo(pedido):
    """The delivery code of an order: XXXX-XXXX from the order number and the secret."""
    d = hmac.new(SECRETO, str(pedido).encode(), hashlib.sha256).digest()
    s = "".join(ALFABETO[b % len(ALFABETO)] for b in d[:8])
    return s[:4] + "-" + s[4:]


def pedidos():
    r = random.Random(5521)
    nums = {"5521", "5512", "5251", "5215", "5152", "5125"}
    while len(nums) < 40:
        nums.add(str(r.randint(4800, 5999)))
    ciudades = ["Pasto", "Popayán", "Cali", "Ipiales", "Tumaco", "Neiva"]
    nombres = ["Mariana", "Julián", "Valentina", "Andrés", "Camila", "Sebastián", "Daniela", "Felipe"]
    apellidos = ["Ortiz", "Benavides", "Muñoz", "Erazo", "Guerrero", "Rosero", "Chamorro", "Delgado"]
    out = {}
    for n in sorted(nums):
        estado = "En reparto" if n == "5521" else r.choice(["En reparto", "En bodega", "Entregado", "En tránsito"])
        out[n] = {"estado": estado, "ciudad": r.choice(ciudades), "nombre": r.choice(nombres), "apellido": r.choice(apellidos),
                  "dia": r.randint(10, 20)}
    return out


PEDIDOS = pedidos()


def tpl(name):
    with open(os.path.join(os.path.dirname(__file__), "plantillas", name), encoding="utf-8") as f:
        return f.read()


def oculto(s):
    return s[:3] + "*" * (len(s) - 3)


def ficha(n):
    p = PEDIDOS[n]
    e = html.escape
    tok = secrets.token_urlsafe(16)
    tokens[tok] = {"pedido": n, "t": time.time(), "usado": False}
    pasos = [("2027-03-%02d 08:14" % p["dia"], "Recibido en bodega Pasto"),
             ("2027-03-%02d 17:40" % (p["dia"] + 1), "En tránsito hacia " + p["ciudad"])]
    if p["estado"] in ("En reparto", "Entregado"):
        pasos.append(("2027-03-%02d 07:55" % (p["dia"] + 2), "Salió a reparto"))
    if p["estado"] == "Entregado":
        pasos.append(("2027-03-%02d 11:20" % (p["dia"] + 2), "Entregado"))
    widget = "" if p["estado"] != "En reparto" else (
        f'<div id="widget-entrega" data-pedido="{n}" data-token="{tok}"></div>')
    return (f'<article class="pedido"><h2>Pedido {n}</h2><p class="estado">{e(p["estado"])}</p>'
            f'<p>Para {e(oculto(p["nombre"]))} {e(oculto(p["apellido"]))} · {e(p["ciudad"])}</p>'
            '<ol class="pasos">' + "".join(f"<li><time>{t}</time> {e(x)}</li>" for t, x in pasos) + "</ol>"
            + widget + "</article>")


def handle(req):
    main = req.port == ports[0]
    p = req.path
    if main and p == "/" and req.method == "GET":
        sid, headers = req.cookies.get("rastreo_sid"), {}
        if sid not in sesiones:
            sid = secrets.token_hex(12)
            sesiones[sid] = secrets.token_urlsafe(18)
            headers["Set-Cookie"] = f"rastreo_sid={sid}; Path=/; HttpOnly; SameSite=Lax"
        return 200, tpl("index.html").replace("{{CSRF}}", sesiones[sid]).replace("{{WIDGET}}", origen(1)), headers
    if main and p == "/rastreo" and req.method == "GET":
        sid = req.cookies.get("rastreo_sid")
        if sid not in sesiones or req.headers.get("x-csrf-token") != sesiones[sid]:
            return 403, '<p class="error">Tu sesión expiró. Recarga la página.</p>'
        n = re.sub(r"\D", "", req.query.get("pedido", ""))
        if n not in PEDIDOS:
            return 404, '<p class="error">No encontramos ese pedido. Revisa el número.</p>'
        return 200, ficha(n)
    if main:
        return (404, {"error": "not found"}) if p.startswith(("/widget", "/api/codigo", "/assets/entrega")) else None
    # the widget's origin
    if p == "/widget" and req.method == "GET":
        n = re.sub(r"\D", "", req.query.get("pedido", ""))
        return 200, tpl("widget.html").replace("{{PEDIDO}}", n).replace("{{PADRE}}", origen(0))
    if p.startswith("/assets/entrega-") and req.method == "GET":
        return None
    if p == "/api/codigo" and req.method == "POST":
        d = req.json if isinstance(req.json, dict) else {}
        t = tokens.get(d.get("token") or "")
        ok = bool(t) and not t["usado"] and t["pedido"] == d.get("pedido") and time.time() - t["t"] < 600
        req.note = {"pedido": d.get("pedido"), "valido": ok}
        if not ok:
            return 403, {"error": "Este enlace ya no es válido. Vuelve a consultar el pedido."}
        t["usado"] = True
        return 200, {"codigo": codigo(t["pedido"])}
    return 404, {"error": "not found"}
