"""Banco Cordillera's online banking, the payments statement: a month filter that opens on the latest
month and ten rows a page. The page swaps rows in place with HTML fragments, behind a session cookie
and the CSRF token the page carries."""
import datetime
import html
import random
import secrets

PORTS = [8104]
PER_PAGE = 10
MONTHS = [(2026, m) for m in range(7, 13)]
LATEST = MONTHS[-1]
NOMBRES = ["julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
ABBR = ["ene.", "feb.", "mar.", "abr.", "may.", "jun.", "jul.", "ago.", "sept.", "oct.", "nov.", "dic."]
PAYEES = ["Pago PSE · Claro Hogar", "Pago PSE · Vanti Gas Natural", "Pago factura · Codensa", "Pago factura · Acueducto de Bogotá",
          "Pago tarjeta de crédito Visa", "Pago PSE · Colsanitas", "Pago PSE · Universidad del Rosario", "Pago PSE · DIAN",
          "Pago con QR · Tiendas D1", "Pago con QR · Panadería La Espiga", "Pago PSE · Movistar", "Pago PSE · Seguros Bolívar",
          "Pago PSE · Conjunto Residencial Altos del Bosque", "Pago con QR · Droguería Colsubsidio", "Pago PSE · Netflix",
          "Pago a llave · Juan Esteban Mora", "Pago a llave · Diana Patricia Ríos", "Pago PSE · Rappi", "Pago PSE · ETB",
          "Pago factura · Gases del Caribe"]
COUNTS = {(2026, 7): 41, (2026, 8): 55, (2026, 9): 63, (2026, 10): 74, (2026, 11): 86, (2026, 12): 29}


def _movements():
    rnd = random.Random(8104)
    out = []
    for (y, m), n in COUNTS.items():
        last = 12 if (y, m) == LATEST else (datetime.date(y + m // 12, m % 12 + 1, 1) - datetime.timedelta(days=1)).day
        for _ in range(n):
            when = datetime.datetime(y, m, rnd.randint(1, last), rnd.randint(6, 22), rnd.randint(0, 59))
            cents = rnd.randint(8, 2400) * 1000 * 100 + rnd.choice([0, 0, 0, 0, 5000, 9000, 4550, 12345])
            estado = rnd.choices(["Aprobado", "Rechazado", "Reversado"], [70, 16, 14])[0]
            out.append({"cuando": when, "desc": rnd.choice(PAYEES), "ref": str(rnd.randint(10 ** 9, 10 ** 10 - 1)),
                        "estado": estado, "centavos": cents})
    out.sort(key=lambda r: r["cuando"], reverse=True)
    return out


MOVEMENTS = _movements()


def month_rows(ym):
    return [r for r in MOVEMENTS if (r["cuando"].year, r["cuando"].month) == ym]


def approved_total(ym):
    """The sum of the month's approved payments, in pesos (what the grader expects for November)."""
    return sum(r["centavos"] for r in month_rows(ym) if r["estado"] == "Aprobado") / 100


sessions = {}


def pesos(cents):
    ent, dec = divmod(cents, 100)
    return "$ " + f"{ent:,}".replace(",", ".") + f",{dec:02d}"


def fragment(ym, page):
    rows = month_rows(ym)
    pages = max(1, -(-len(rows) // PER_PAGE))
    page = min(max(page, 1), pages)
    body = []
    for r in rows[(page - 1) * PER_PAGE:page * PER_PAGE]:
        c = r["cuando"]
        body.append(f'<tr><td>{c.day} {ABBR[c.month - 1]} {c.year} <small>{c:%H:%M}</small></td>'
                    f'<td>{html.escape(r["desc"])}</td><td>{r["ref"]}</td>'
                    f'<td><span class="estado {r["estado"].lower()}">{r["estado"]}</span></td>'
                    f'<td class="valor">{pesos(r["centavos"])}</td></tr>')
    if not body:
        body.append('<tr><td colspan="5">No hay movimientos en este mes.</td></tr>')
    pager = [f'<button type="button" data-pagina="{page - 1}"{" disabled" if page == 1 else ""}>Anterior</button>']
    for i in range(1, pages + 1):
        cur = ' aria-current="page"' if i == page else ""
        pager.append(f'<button type="button" data-pagina="{i}"{cur}>{i}</button>')
    pager.append(f'<button type="button" data-pagina="{page + 1}"{" disabled" if page == pages else ""}>Siguiente</button>')
    info = f'<p class="info">Página {page} de {pages} · {len(rows)} movimientos</p>'
    return f'<tbody id="filas">{"".join(body)}</tbody>', f'<nav id="paginas">{"".join(pager)}</nav>{info}', page


PAGE = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><meta name="csrf" content="{csrf}">
<title>Movimientos · Banco Cordillera</title><link rel="stylesheet" href="/estilo.css"></head>
<body><header><strong>Banco Cordillera</strong> · Banca en línea <span class="usuario">Hola, Sebastián</span></header>
<main><h1>Movimientos</h1><p>Cuenta de ahorros **** 4821 · Pagos realizados desde la cuenta</p>
<label>Mes <select id="mes">{options}</select></label>
<table><thead><tr><th>Fecha</th><th>Descripción</th><th>Referencia</th><th>Estado</th><th class="valor">Valor</th></tr></thead>
{tbody}</table><div id="pie">{pager}</div></main>
<script src="/assets/movimientos.js" defer></script></body></html>"""


def handle(req):
    if req.path == "/" and req.method == "GET":
        sid, csrf = secrets.token_urlsafe(18), secrets.token_urlsafe(18)
        sessions[sid] = csrf
        opts = "".join(f'<option value="{y}-{m:02d}"{" selected" if (y, m) == LATEST else ""}>{NOMBRES[i].capitalize()} {y}</option>'
                       for i, (y, m) in enumerate(MONTHS))
        tbody, pager, _ = fragment(LATEST, 1)
        req.note = {"mes": "%d-%02d" % LATEST, "pagina": 1}
        page = PAGE.replace("{csrf}", csrf).replace("{options}", opts).replace("{tbody}", tbody).replace("{pager}", pager)
        return 200, page, {"Set-Cookie": f"sesion={sid}; Path=/; HttpOnly; SameSite=Strict"}
    if req.path == "/movimientos/tabla" and req.method == "GET":
        sid = req.cookies.get("sesion")
        if sid not in sessions or req.headers.get("x-csrf-token") != sessions[sid]:
            return 401, "<p>Tu sesión terminó. Vuelve a ingresar.</p>"
        try:
            y, m = (int(x) for x in req.query.get("mes", "").split("-"))
            page = int(req.query.get("pagina", "1"))
        except ValueError:
            return 400, "<p>Solicitud inválida.</p>"
        if (y, m) not in MONTHS:
            return 400, "<p>Ese mes no está disponible.</p>"
        tbody, pager, page = fragment((y, m), page)
        req.note = {"mes": "%d-%02d" % (y, m), "pagina": page}
        return 200, tbody + pager
    return None
