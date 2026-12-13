"""Café Montaña's checkout: the open order and the payment endpoint."""
import random
import secrets

PORTS = [8201]
PRODUCTOS = [("Café de origen Huila 500 g", 38900), ("Café Sierra Nevada 250 g", 24500), ("Prensa francesa 600 ml", 89000),
             ("Molino manual de cerámica", 132000), ("Filtros de papel x100", 12900), ("Taza de barro 300 ml", 27000)]
METODOS = {"tarjeta": "Tarjeta de crédito", "pse": "PSE", "nequi": "Nequi"}


def pedido():
    rnd = random.Random(8201)
    items = [{"nombre": n, "precio": p, "cantidad": rnd.randint(1, 3)} for n, p in rnd.sample(PRODUCTOS, 4)]
    envio = 0 if sum(i["precio"] * i["cantidad"] for i in items) >= 150000 else 9900
    return {"numero": "CM-" + str(rnd.randint(10000, 99999)), "items": items, "envio": envio,
            "total": sum(i["precio"] * i["cantidad"] for i in items) + envio}


def handle(req):
    if req.path == "/api/pedido" and req.method == "GET":
        return 200, pedido()
    if req.path == "/api/pagos" and req.method == "POST":
        d = req.json if isinstance(req.json, dict) else {}
        p = pedido()
        if d.get("pedido") != p["numero"]:
            return 409, {"error": "El pedido ya no está abierto."}
        if d.get("metodo") not in METODOS:
            return 422, {"error": "Elige un método de pago."}
        ref = "PAG-" + secrets.token_hex(3).upper()
        req.note = {"pedido": p["numero"], "metodo": d["metodo"], "total": p["total"], "referencia": ref}
        return 201, {"referencia": ref, "total": p["total"]}
    return None
