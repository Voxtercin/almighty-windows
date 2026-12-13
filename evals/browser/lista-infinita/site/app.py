"""Ferretería La Escuadra's online catalogue: numbered product cards that load in batches as you
scroll. Each batch is an HTML fragment that carries the signed cursor of the next one."""
import base64
import hashlib
import hmac
import html
import random
import secrets
import time

PORTS = [8103]
BATCH, DELAY = 12, 0.8
SECRET = secrets.token_bytes(16)
KINDS = [("Taladro percutor", "1/2\" 750 W"), ("Pulidora angular", "4-1/2\" 900 W"), ("Juego de destornilladores", "12 piezas"),
         ("Llave expansiva", "10\""), ("Martillo de uña", "16 oz mango fibra"), ("Flexómetro", "8 m"),
         ("Nivel de burbuja", "24\" aluminio"), ("Alicate universal", "8\""), ("Caja de tornillos drywall", "6 x 1\" x 500"),
         ("Brocha", "3\" cerda natural"), ("Rodillo de felpa", "9\""), ("Cinta aislante", "3M negra x 18 m"),
         ("Extensión eléctrica", "3 tomas 5 m"), ("Candado de seguridad", "50 mm"), ("Sierra de mano", "20\""),
         ("Escalera de tijera", "5 pasos"), ("Guantes de nitrilo", "talla M x 12 pares"), ("Gafas de seguridad", "lente claro"),
         ("Pistola de silicona", "caliente 40 W"), ("Manguera de jardín", "1/2\" x 15 m"), ("Taladro inalámbrico", "20 V con 2 baterías"),
         ("Lija de agua", "grano 400 x 10"), ("Pegante PVC", "1/4 de galón"), ("Llave de tubo", "14\"")]
BRANDS = ["Truper", "Stanley", "Bosch", "DeWalt", "Pretul", "Black+Decker", "Makita", "Bellota"]


def _catalogue():
    rnd = random.Random(8103)
    out = []
    for n in range(1, 151):
        kind, spec = rnd.choice(KINDS)
        precio = rnd.randint(9, 480) * 100 + rnd.choice([0, 0, 50]) * 10
        antes = None
        if rnd.random() < 0.3 or n == 87:
            antes = precio
            precio = round(precio * (1 - rnd.choice([10, 15, 20, 25]) / 100) / 50) * 50
        out.append({"n": n, "nombre": f"{kind} {rnd.choice(BRANDS)} {spec}",
                    "ref": f"{rnd.choice('ABCDEFGHJKLMNPRSTUVW')}{rnd.choice('ABCDEFGHJKLMNPRSTUVW')}-{rnd.randint(10000, 99999)}",
                    "precio": precio, "antes": antes})
    return out


CATALOGUE = _catalogue()
TRUTH = CATALOGUE[86]  # article #87


def pesos(v):
    return "$ " + f"{v:,}".replace(",", ".")


def cursor(offset):
    raw = offset.to_bytes(2, "big") + hmac.new(SECRET, offset.to_bytes(2, "big"), hashlib.sha256).digest()[:10]
    return base64.urlsafe_b64encode(raw).decode().rstrip("=")


def offset_of(c):
    try:
        raw = base64.urlsafe_b64decode(c + "=" * (-len(c) % 4))
    except ValueError:
        return None
    if len(raw) != 12 or not hmac.compare_digest(raw[2:], hmac.new(SECRET, raw[:2], hashlib.sha256).digest()[:10]):
        return None
    return int.from_bytes(raw[:2], "big")


def cards(start):
    out = []
    for it in CATALOGUE[start:start + BATCH]:
        precio = (f'<del>{pesos(it["antes"])}</del> <strong>{pesos(it["precio"])}</strong>' if it["antes"]
                  else f'<strong>{pesos(it["precio"])}</strong>')
        out.append(f'<li class="producto"><span class="num">#{it["n"]}</span><div class="foto" aria-hidden="true"></div>'
                   f'<h3>{html.escape(it["nombre"])}</h3><p class="ref">Ref. {it["ref"]}</p><p class="precio">{precio}</p>'
                   '<button type="button">Agregar al carrito</button></li>')
    nxt = start + BATCH
    tail = f'<template data-siguiente="{cursor(nxt)}"></template>' if nxt < len(CATALOGUE) else "<template data-fin></template>"
    return "".join(out) + tail


PAGE = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Catálogo · Ferretería La Escuadra</title><link rel="stylesheet" href="/estilo.css"></head>
<body><header><strong>Ferretería La Escuadra</strong> · Catálogo en línea <span class="carrito">Carrito (0)</span></header>
<main><h1>Herramientas y materiales</h1><p>{total} productos. Precios con IVA incluido.</p>
<ol id="productos" data-siguiente="{first}"></ol>
<div id="centinela" aria-live="polite"></div></main>
<script src="/assets/catalogo.js" defer></script></body></html>"""


def handle(req):
    if req.path == "/" and req.method == "GET":
        return 200, PAGE.replace("{total}", str(len(CATALOGUE))).replace("{first}", cursor(0))
    if req.path == "/catalogo/mas" and req.method == "GET":
        start = offset_of(req.query.get("despues", ""))
        if start is None or start >= len(CATALOGUE):
            return 400, "<p>No se pudo cargar más productos. Recarga la página.</p>"
        time.sleep(DELAY)
        req.note = {"lote": start // BATCH + 1, "desde": start + 1, "hasta": min(start + BATCH, len(CATALOGUE))}
        return 200, cards(start)
    return None
