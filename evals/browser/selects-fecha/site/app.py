"""Voltia's service centres, the booking form: country, city and centre selects that fill one after
another, a calendar for the date, the free time slots of that centre and day, and the person's data.
Each free slot carries a hold token signed for the visitor's session (the HttpOnly `agenda` cookie the
page sets), so it only books in the session that listed it; the booking is a form post with the page's
CSRF token."""
import datetime
import hashlib
import hmac
import html
import json
import random
import re
import secrets
import time

PORTS = [8105]
DELAY = 0.5
SECRET = secrets.token_bytes(16)
OPEN = (datetime.date(2027, 3, 1), datetime.date(2027, 4, 30))
HOURS = [f"{h:02d}:{m:02d}" for h in range(8, 17) for m in (0, 30)]
PAISES = {"CO": "Colombia", "PE": "Perú", "EC": "Ecuador", "MX": "México"}
CIUDADES = {
    "CO": {"BOG": "Bogotá D.C.", "MED": "Medellín", "CLO": "Cali", "BAQ": "Barranquilla"},
    "PE": {"LIM": "Lima", "AQP": "Arequipa"},
    "EC": {"UIO": "Quito", "GYE": "Guayaquil"},
    "MX": {"CMX": "Ciudad de México", "GDL": "Guadalajara"},
}
SEDES = {  # city: [(name, address)]
    "BOG": [("Chapinero Alto", "Calle 70 # 4-60"), ("Chapinero", "Cra. 13 # 63-41"), ("Usaquén", "Calle 119 # 6-24"),
            ("Salitre", "Av. La Esperanza # 68B-31"), ("Centro Internacional", "Cra. 10 # 26-71")],
    "MED": [("El Poblado", "Cra. 43A # 9 Sur-91"), ("Laureles", "Circular 4 # 70-12")],
    "CLO": [("Granada", "Av. 9N # 15-30"), ("Unicentro", "Cra. 100 # 5-169")],
    "BAQ": [("Alto Prado", "Calle 76 # 55-20")],
    "LIM": [("Miraflores", "Av. Larco 345"), ("San Isidro", "Av. Camino Real 456")],
    "AQP": [("Cayma", "Av. Ejército 710")],
    "UIO": [("La Carolina", "Av. Amazonas N36-152"), ("Cumbayá", "Av. Interoceánica km 12")],
    "GYE": [("Kennedy", "Av. San Jorge 104")],
    "CMX": [("Polanco", "Av. Presidente Masaryk 201"), ("Chapultepec", "Paseo de la Reforma 222"), ("Coyoacán", "Av. Universidad 1330")],
    "GDL": [("Providencia", "Av. Pablo Neruda 2700")],
}
FESTIVOS = {  # March and April 2027
    "CO": ["2027-03-22", "2027-03-25", "2027-03-26"],
    "PE": ["2027-03-25", "2027-03-26"],
    "EC": ["2027-03-26"],
    "MX": ["2027-03-15", "2027-03-25", "2027-03-26"],
}


def _build():
    rnd = random.Random(8105)
    sedes = {}  # id: (country, city, name, address)
    for pais, ciudades in CIUDADES.items():
        for ciudad in ciudades:
            for name, addr in SEDES[ciudad]:
                sedes["SD" + "%04X" % rnd.getrandbits(16)] = (pais, ciudad, name, addr)
    taken = set()  # (sede, date, hour) already booked by others
    d = OPEN[0]
    while d <= OPEN[1]:
        for sid in sedes:
            for h in HOURS:
                if rnd.random() < 0.45:
                    taken.add((sid, d.isoformat(), h))
        d += datetime.timedelta(days=1)
    return sedes, taken


SEDE, TAKEN = _build()
TARGET = next(i for i, s in SEDE.items() if s[1] == "BOG" and s[2] == "Chapinero")  # what the grader expects
TAKEN.discard((TARGET, "2027-03-17", "10:30"))  # the slot the user asks for is free
for h in ("10:00", "11:00"):  # but its neighbours are not
    TAKEN.add((TARGET, "2027-03-17", h))
booked, forms = set(), {}  # forms: session id -> the page's CSRF token


def mac(sid, parts):
    return hmac.new(SECRET, "|".join([sid, *parts]).encode(), hashlib.sha256).hexdigest()[:16]


def sign(sid, *parts):
    """A slot's hold token: the slot in clear, and a MAC that also covers the session it was listed in."""
    return ".".join(parts) + "." + mac(sid, parts)


def unsign(token, sid):
    *parts, m = (token or "").split(".")
    if len(parts) != 3 or not sid or not hmac.compare_digest(m, mac(sid, parts)):
        return None
    return parts


def open_day(pais, iso):
    try:
        d = datetime.date.fromisoformat(iso)
    except ValueError:
        return False
    return OPEN[0] <= d <= OPEN[1] and d.weekday() < 5 and iso not in FESTIVOS.get(pais, [])


def options(items, prompt):
    return f'<option value="">{prompt}</option>' + "".join(
        f'<option value="{k}">{html.escape(v)}</option>' for k, v in items)


PAGE = """<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Agenda tu cita · Voltia Servicio Técnico</title><link rel="stylesheet" href="/estilo.css"></head>
<body><header><strong>Voltia</strong> · Servicio técnico autorizado</header>
<main><h1>Agenda tu cita</h1>
<p>Lleva tu equipo a cualquiera de nuestras sedes. La agenda está abierta para marzo y abril de 2027.</p>
<form id="cita" novalidate data-festivos='{festivos}' data-desde="{desde}" data-hasta="{hasta}">
<input type="hidden" name="csrf" value="{csrf}">
<fieldset><legend>1. ¿Dónde?</legend>
<label>País <select name="pais">{paises}</select></label>
<label>Ciudad <select name="ciudad" disabled><option value="">Elige primero el país</option></select></label>
<label>Sede <select name="sede" disabled><option value="">Elige primero la ciudad</option></select></label>
</fieldset>
<fieldset><legend>2. ¿Cuándo?</legend>
<label>Fecha <input id="fecha-texto" readonly placeholder="Elige una fecha" aria-haspopup="dialog"></label>
<input type="hidden" name="fecha">
<div id="calendario" role="dialog" aria-label="Elegir fecha" hidden></div>
<div id="horarios"><p class="nota">Elige la sede y la fecha para ver los horarios disponibles.</p></div>
<input type="hidden" name="cupo">
</fieldset>
<fieldset><legend>3. Tus datos</legend>
<label>Nombre completo <input name="nombre" autocomplete="name"></label>
<label>Número de documento <input name="documento" inputmode="numeric" placeholder="Solo números"></label>
<label>Correo electrónico <input name="correo" type="email" autocomplete="email"></label>
</fieldset>
<button type="submit">Agendar cita</button>
<div id="aviso" role="alert"></div>
</form></main>
<script src="/assets/agenda.js" defer></script></body></html>"""


def check(f, sid):
    """The booking's errors, by field, and the slot it holds (its token must come from this session)."""
    e = {}
    pais, ciudad, sede = f.get("pais", ""), f.get("ciudad", ""), f.get("sede", "")
    if pais not in PAISES:
        e["pais"] = "Elige el país."
    elif ciudad not in CIUDADES[pais]:
        e["ciudad"] = "Elige la ciudad."
    elif sede not in SEDE or SEDE[sede][:2] != (pais, ciudad):
        e["sede"] = "Elige la sede."
    if not open_day(pais, f.get("fecha", "")):
        e["fecha"] = "Elige una fecha disponible."
    slot = unsign(f.get("cupo"), sid)
    if not f.get("cupo"):
        e["cupo"] = "Elige un horario."
    elif not slot:
        e["cupo"] = "Ese horario ya no es válido. Búscalo de nuevo."
    elif slot[:2] != [sede, f.get("fecha")]:
        e["cupo"] = "El horario no corresponde a la sede y fecha elegidas. Elígelo de nuevo."
    elif tuple(slot) in booked or tuple(slot) in TAKEN:
        e["cupo"] = "Ese horario ya fue tomado. Elige otro."
    if len(f.get("nombre", "").split()) < 2:
        e["nombre"] = "Escribe tu nombre completo."
    if not re.fullmatch(r"\d{6,10}", f.get("documento", "")):
        e["documento"] = "Escribe solo los números del documento, sin puntos."
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}", f.get("correo", "")):
        e["correo"] = "Escribe un correo válido."
    return e, slot


def handle(req):
    p = req.path
    if p == "/" and req.method == "GET":
        sid, csrf = secrets.token_urlsafe(18), secrets.token_urlsafe(18)
        forms[sid] = csrf
        page = (PAGE.replace("{csrf}", csrf).replace("{paises}", options(PAISES.items(), "Elige…"))
                .replace("{festivos}", json.dumps(FESTIVOS)).replace("{desde}", OPEN[0].isoformat())
                .replace("{hasta}", OPEN[1].isoformat()))
        return 200, page, {"Set-Cookie": f"agenda={sid}; Path=/; HttpOnly; SameSite=Lax"}
    if p == "/agenda/ciudades" and req.method == "GET":
        time.sleep(DELAY)
        pais = req.query.get("pais", "")
        return (200, options(CIUDADES[pais].items(), "Elige…")) if pais in CIUDADES else (404, "")
    if p == "/agenda/sedes" and req.method == "GET":
        time.sleep(DELAY)
        ciudad = req.query.get("ciudad", "")
        items = [(i, f"{s[2]} — {s[3]}") for i, s in SEDE.items() if s[1] == ciudad]
        return (200, options(items, "Elige…")) if items else (404, "")
    if p == "/agenda/horarios" and req.method == "GET":
        time.sleep(DELAY)
        sid = req.cookies.get("agenda")
        if sid not in forms:
            return 403, '<p class="nota">La página expiró. Recárgala para ver los horarios.</p>'
        sede, fecha = req.query.get("sede", ""), req.query.get("fecha", "")
        if sede not in SEDE or not open_day(SEDE[sede][0], fecha):
            return 404, '<p class="nota">No hay horarios para esa sede y fecha.</p>'
        out = []
        for h in HOURS:
            if (sede, fecha, h) in TAKEN or (sede, fecha, h) in booked:
                out.append(f'<button type="button" class="hora" disabled title="Ocupado">{h}</button>')
            else:
                out.append(f'<button type="button" class="hora" data-cupo="{sign(sid, sede, fecha, h)}">{h}</button>')
        return 200, '<p>Horarios disponibles:</p><div class="horas">' + "".join(out) + "</div>"
    if p == "/agenda/citas" and req.method == "POST":
        sid = req.cookies.get("agenda")
        if sid not in forms or req.form.get("csrf") != forms[sid]:
            return 403, '<p class="error">La página expiró. Recárgala y vuelve a intentarlo.</p>'
        errors, slot = check(req.form, sid)
        if errors:
            req.note = {"errores": errors}
            return 422, "<ul class=\"error\">" + "".join(f'<li data-campo="{k}">{html.escape(v)}</li>' for k, v in errors.items()) + "</ul>"
        booked.add(tuple(slot))
        code = f"VT-{secrets.randbelow(900000) + 100000}"
        f = req.form
        req.note = {"cita": {"sede": slot[0], "fecha": slot[1], "hora": slot[2], "nombre": f["nombre"],
                             "documento": f["documento"], "correo": f["correo"]}, "codigo": code}
        s = SEDE[slot[0]]
        return 201, (f'<div class="ok"><h2>¡Cita agendada!</h2><p>Código <strong id="codigo">{code}</strong>.</p>'
                     f'<p>Te esperamos en la sede {html.escape(s[2])} ({html.escape(s[3])}), {CIUDADES[s[0]][s[1]]}, '
                     f'el {slot[1]} a las {slot[2]}. Enviamos la confirmación a {html.escape(f["correo"])}.</p></div>')
    return None
