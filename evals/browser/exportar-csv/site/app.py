"""Café Altamira's sales reports: the table comes as server-rendered rows per region; the CSV export
is built in the page, after the server issues an export id behind a session cookie and a CSRF token."""
import html
import os
import random
import secrets

PORTS = [8107]
REGIONES = {
    "andina": ("Andina", ["Bogotá", "Medellín", "Bucaramanga", "Manizales", "Pereira", "Tunja", "Ibagué"]),
    "caribe": ("Caribe", ["Barranquilla", "Cartagena", "Santa Marta", "Montería", "Valledupar"]),
    "pacifico": ("Pacífico", ["Cali", "Buenaventura", "Quibdó", "Tumaco"]),
    "orinoquia": ("Orinoquía", ["Villavicencio", "Yopal", "Arauca"]),
    "amazonia": ("Amazonía", ["Leticia", "Florencia", "Mocoa"]),
}
PRODUCTOS = {"Café molido 500 g": (18900, 26400), "Café en grano 1 kg": (34000, 46000),
             "Café descafeinado 250 g": (12500, 17800), "Cápsulas x 10": (14800, 19900),
             "Café tostado 2,5 kg": (79000, 98000), "Filtros de tela x 3": (9000, 13000)}
sesiones = {}  # sid -> csrf


def ventas():
    """The seeded sales of the quarter, in report order (date, then invoice)."""
    r = random.Random(2027)
    a = ["Tienda", "Minimercado", "Supermercado", "Cafetería", "Panadería", "Distribuidora", "Granero"]
    b = ["La Esquina", "El Paisa", "San Rafael", "Los Pinos", "La Floresta", "El Prado", "Doña Rosa", "Santa Lucía"]
    clientes = [f"{x} {y}" for x in a for y in b] + ['Minimercado "La 14"', 'Cafetería "El Rincón"']
    out, n = [], 4100
    for _ in range(150):
        reg = r.choices(list(REGIONES), [5, 3, 2, 1, 1])[0]
        prod = r.choice(list(PRODUCTOS))
        lo, hi = PRODUCTOS[prod]
        n += r.randint(1, 9)
        out.append({"fecha": f"2027-{r.randint(1, 3):02d}-{r.randint(1, 28):02d}", "factura": f"FV-{n}",
                    "cliente": r.choice(clientes), "ciudad": r.choice(REGIONES[reg][1]), "region": reg,
                    "producto": prod, "unidades": r.randint(2, 120), "precio": r.randrange(lo, hi, 100),
                    "descuento": r.choice([0, 0, 0, 5, 10, 15])})
    return sorted(out, key=lambda v: (v["fecha"], v["factura"]))


VENTAS = ventas()


def tpl(name):
    """A template from plantillas/, from the directory or from inside the .pyz."""
    return __loader__.get_data(os.path.join(os.path.dirname(__file__), "plantillas", name)).decode()


def pesos(n):
    return "$ " + f"{n:,}".replace(",", ".")


def fila(v):
    e = html.escape
    neto = v["unidades"] * v["precio"] * (100 - v["descuento"]) // 100
    return (f'<tr data-fecha="{v["fecha"]}" data-factura="{v["factura"]}" data-cliente="{e(v["cliente"])}" '
            f'data-ciudad="{e(v["ciudad"])}" data-producto="{e(v["producto"])}" data-unidades="{v["unidades"]}" '
            f'data-precio="{v["precio"]}" data-descuento="{v["descuento"]}">'
            f'<td>{v["fecha"]}</td><td>{v["factura"]}</td><td>{e(v["cliente"])}</td><td>{e(v["ciudad"])}</td>'
            f'<td>{e(v["producto"])}</td><td class="n">{v["unidades"]}</td><td class="n">{pesos(v["precio"])}</td>'
            f'<td class="n">{v["descuento"]}%</td><td class="n">{pesos(neto)}</td></tr>')


def ok_session(req):
    sid = req.cookies.get("altamira_sid")
    return sid in sesiones and req.headers.get("x-csrf-token") == sesiones[sid]


def handle(req):
    if req.path == "/" and req.method == "GET":
        sid, headers = req.cookies.get("altamira_sid"), {}
        if sid not in sesiones:
            sid = secrets.token_hex(12)
            sesiones[sid] = secrets.token_urlsafe(18)
            headers["Set-Cookie"] = f"altamira_sid={sid}; Path=/; HttpOnly; SameSite=Lax"
        ops = "".join(f'<option value="{k}">{v[0]}</option>' for k, v in REGIONES.items())
        return 200, tpl("index.html").replace("{{CSRF}}", sesiones[sid]).replace("{{REGIONES}}", ops), headers
    if req.path == "/ventas/filas" and req.method == "GET":
        if not ok_session(req):
            return 403, '<tr><td colspan="9">Tu sesión expiró. Recarga la página.</td></tr>'
        reg = req.query.get("region", "todas")
        rows = [v for v in VENTAS if reg in ("todas", v["region"])]
        return 200, "".join(fila(v) for v in rows), {"X-Total": str(len(rows))}
    if req.path == "/api/exportaciones" and req.method == "POST":
        if not ok_session(req):
            return 403, {"error": "Tu sesión expiró. Recarga la página."}
        reg = (req.json or {}).get("region") if isinstance(req.json, dict) else None
        if reg != "todas" and reg not in REGIONES:
            return 422, {"error": "Región no válida."}
        i = "EXP-" + secrets.token_hex(4).upper()
        req.note = {"exportacion": i, "region": reg}
        return 201, {"id": i}
    return None
