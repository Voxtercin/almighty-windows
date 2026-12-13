"""Nubecampo's subscriptions admin: a paginated client table, rendered on the server. Cancelling asks
for a native confirm() in the page, then a modal (reason, the client code typed again) with a one-time
nonce, all behind a session cookie and a CSRF token."""
import html
import os
import random
import re
import secrets
import unicodedata
import urllib.parse

PORTS = [8110]
POR_PAGINA = 15
LOOK = ["C-3307", "C-3370", "C-3037", "C-3730", "C-3073", "C-3703", "C-0337"]
PLANES = ["Básico", "Profesional", "Empresarial"]
CIUDADES = ["Bogotá", "Medellín", "Cali", "Barranquilla", "Bucaramanga", "Pereira", "Manizales", "Cartagena", "Ibagué", "Pasto"]
MOTIVOS = {"precio": "Precio muy alto", "proveedor": "Cambio de proveedor", "cierre": "Cierre del negocio",
           "servicio": "Insatisfacción con el servicio", "otro": "Otro motivo"}
ESTADOS = {"activa": "Activa", "mora": "En mora", "cancelada": "Cancelada"}


def clientes():
    """The seeded clients, sorted by name as the table shows them."""
    r = random.Random(3307)
    a = ["Agropecuaria", "Café", "Lácteos", "Ferretería", "Distribuidora", "Panadería", "Textiles", "Transportes",
         "Inversiones", "Droguería", "Papelería", "Muebles", "Comercializadora", "Frutas", "Calzado", "Hotel"]
    b = ["del Sur", "La Esperanza", "El Roble", "Santa Fe", "Los Andes", "La Ceiba", "San José", "La Sabana",
         "El Mirador", "Las Palmas", "Altamira", "El Nogal", "Buenavista", "La Pradera", "Monteverde", "El Trébol"]
    names = sorted({f"{x} {y}" for x in a for y in b})
    r.shuffle(names)
    codes = list(LOOK)
    while len(codes) < 58:
        c = f"C-{r.randint(1000, 9899)}"
        if c not in codes and "33" not in c and "37" not in c:
            codes.append(c)
    out = []
    for i, c in enumerate(codes):
        estado = "activa" if c in LOOK[:3] else r.choices(["activa", "mora", "cancelada"], [7, 2, 1])[0]
        out.append({"codigo": c, "nombre": names[i] + r.choice([" S.A.S.", " Ltda.", " S.A.S.", ""]),
                    "plan": r.choice(PLANES), "ciudad": r.choice(CIUDADES),
                    "desde": f"20{r.randint(19, 26)}-{r.randint(1, 12):02d}-{r.randint(1, 28):02d}", "estado": estado})
    return sorted(out, key=lambda x: x["nombre"])


CLIENTES = {c["codigo"]: c for c in clientes()}
sesiones = {}  # sid -> {"csrf": token, "nonces": {nonce: codigo}}


def tpl(name):
    """A template from plantillas/, from the directory or from inside the .pyz."""
    return __loader__.get_data(os.path.join(os.path.dirname(__file__), "plantillas", name)).decode()


def plain(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


def fila(c):
    e = html.escape
    accion = (f'<button type="button" class="cancelar" data-codigo="{e(c["codigo"])}" data-nombre="{e(c["nombre"])}">'
              "Cancelar suscripción</button>") if c["estado"] != "cancelada" else "—"
    return (f'<tr data-codigo="{e(c["codigo"])}"><td class="codigo">{e(c["codigo"])}</td><td>{e(c["nombre"])}</td>'
            f'<td>{e(c["plan"])}</td><td>{e(c["ciudad"])}</td><td>{c["desde"]}</td>'
            f'<td><span class="estado {c["estado"]}">{ESTADOS[c["estado"]]}</span></td><td>{accion}</td></tr>')


def sesion(req):
    sid = req.cookies.get("panel_sid")
    if sid in sesiones:
        return sid, {}
    sid = secrets.token_hex(12)
    sesiones[sid] = {"csrf": secrets.token_urlsafe(18), "nonces": {}}
    return sid, {"Set-Cookie": f"panel_sid={sid}; Path=/; HttpOnly; SameSite=Lax"}


def listado(req):
    sid, headers = sesion(req)
    q = req.query.get("q", "").strip()
    rows = [c for c in CLIENTES.values() if not q or plain(q) in plain(c["codigo"] + " " + c["nombre"])]
    rows.sort(key=lambda x: x["nombre"])
    paginas = max(1, -(-len(rows) // POR_PAGINA))
    try:
        pagina = min(max(1, int(req.query.get("pagina", "1"))), paginas)
    except ValueError:
        pagina = 1
    vista = rows[(pagina - 1) * POR_PAGINA: pagina * POR_PAGINA]
    nav = []
    for n in range(1, paginas + 1):
        href = "/clientes?" + urllib.parse.urlencode({**({"q": q} if q else {}), "pagina": n})
        nav.append(f'<span aria-current="page">{n}</span>' if n == pagina else f'<a href="{html.escape(href)}">{n}</a>')
    if pagina < paginas:
        href = "/clientes?" + urllib.parse.urlencode({**({"q": q} if q else {}), "pagina": pagina + 1})
        nav.append(f'<a href="{html.escape(href)}" rel="next">Siguiente ›</a>')
    body = (tpl("clientes.html")
            .replace("{{CSRF}}", sesiones[sid]["csrf"])
            .replace("{{Q}}", html.escape(q))
            .replace("{{FILAS}}", "".join(fila(c) for c in vista) or '<tr><td colspan="7">Sin resultados.</td></tr>')
            .replace("{{TOTAL}}", f"{len(rows)} clientes · página {pagina} de {paginas}")
            .replace("{{PAGINAS}}", " ".join(nav)))
    return 200, body, headers


def modal(codigo, nonce):
    c = CLIENTES[codigo]
    e = html.escape
    ops = "".join(f'<option value="{k}">{v}</option>' for k, v in MOTIVOS.items())
    return (f'<form id="form-cancelar" method="dialog" data-codigo="{e(codigo)}">'
            f'<h2>Cancelar suscripción</h2><p>{e(c["nombre"])} · plan {e(c["plan"])}</p>'
            f'<input type="hidden" name="nonce" value="{nonce}">'
            f'<label>Motivo de la cancelación <select name="motivo" required><option value="">Elige…</option>{ops}</select></label>'
            f'<label>Para confirmar, escribe el código del cliente <input name="confirmacion" autocomplete="off" placeholder="C-0000"></label>'
            f'<p class="error" id="error-modal" role="alert"></p>'
            f'<div class="acciones"><button type="button" class="cerrar">Volver</button>'
            f'<button type="submit" class="peligro">Cancelar suscripción</button></div></form>')


def handle(req):
    p = req.path
    if p == "/" and req.method == "GET":
        return 302, "", {"Location": "/clientes"}
    if p == "/clientes" and req.method == "GET":
        return listado(req)
    m = re.fullmatch(r"/clientes/(C-\d{4})/(cancelacion|cancelar)", p)
    if not (m and req.method == "POST"):
        return None
    codigo, paso = m.groups()
    s = sesiones.get(req.cookies.get("panel_sid"))
    csrf = req.headers.get("x-csrf-token") if paso == "cancelacion" else req.form.get("csrf")
    if not s or csrf != s["csrf"]:
        return 403, '<p class="error">La sesión expiró. Recarga la página.</p>'
    c = CLIENTES.get(codigo)
    if not c:
        return 404, '<p class="error">Ese cliente no existe.</p>'
    if c["estado"] == "cancelada":
        return 409, '<p class="error">Esa suscripción ya está cancelada.</p>'
    if paso == "cancelacion":
        nonce = secrets.token_urlsafe(12)
        s["nonces"][nonce] = codigo
        req.note = {"inicio": codigo}
        return 200, modal(codigo, nonce)
    f = req.form
    err = None
    if s["nonces"].get(f.get("nonce")) != codigo:
        err = "La confirmación no es válida. Vuelve a empezar desde la tabla."
    elif f.get("motivo") not in MOTIVOS:
        err = "Elige el motivo de la cancelación."
    elif (f.get("confirmacion") or "").strip().upper() != codigo:
        err = "El código que escribiste no corresponde a este cliente."
    if err:
        req.note = {"rechazo": err, "codigo": codigo}
        return 422, f'<p class="error">{html.escape(err)}</p>'
    del s["nonces"][f["nonce"]]
    c["estado"] = "cancelada"
    req.note = {"cancelada": codigo, "motivo": f["motivo"]}
    return 200, fila(c)
