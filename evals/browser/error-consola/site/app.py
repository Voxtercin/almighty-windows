"""Mercado Verde's shop: our own catalogue plus the Del Huerto supplier's feed."""
import random

PORTS = [8202]
PROPIOS = ["Aguacate Hass x 3", "Banano criollo x 6", "Tomate chonto 1 kg", "Arepas de maíz x 10",
           "Queso campesino 500 g", "Café Tolima 250 g", "Panela orgánica 1 kg", "Huevos AA x 12"]
HUERTO = ["Lechuga crespa", "Espinaca 250 g", "Mora de Castilla 500 g", "Lulo 1 kg"]


def feed(rnd):
    """The supplier's daily feed, as it arrives: one 'code;name;price' line per product."""
    return "\n".join(f"DH{i + 1:03};{n};{rnd.randint(30, 160) * 100}" for i, n in enumerate(HUERTO))


def catalogo():
    rnd = random.Random(8202)
    out = [{"id": f"MV{i + 1:03}", "nombre": n, "precio": rnd.randint(30, 250) * 100, "origen": "Mercado Verde"}
           for i, n in enumerate(PROPIOS)]
    for line in feed(rnd).splitlines():
        code, nombre, precio = line.split(";")
        out.append({"id": code, "nombre": nombre, "precio": precio, "origen": "Del Huerto"})
    rnd.shuffle(out)
    return out


def handle(req):
    if req.path == "/api/productos" and req.method == "GET":
        return 200, catalogo()
    return None
