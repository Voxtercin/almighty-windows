"""Tienda Aurora: a customer account whose session lives in the browser (a token in localStorage).
The site keeps only the token's hash; nobody's password is written anywhere."""
import hashlib
import re

try:
    from session_hash import HASH
except ImportError:
    HASH = None

PORTS = [8111]
CLIENTE = {"nombre": "Camila Rojas", "correo": "camila.rojas@correo.example"}
CIUDADES = ["Bogotá", "Medellín", "Cali", "Barranquilla", "Bucaramanga"]
pedidos = {
    "P-2231": {"fecha": "2026-12-09", "estado": "En preparación", "total": 189900, "direccion": "Carrera 7 # 71-21, oficina 1203", "ciudad": "Bogotá"},
    "P-2219": {"fecha": "2026-12-06", "estado": "En preparación", "total": 312500, "direccion": "Avenida 68 # 23-45, casa 3", "ciudad": "Bogotá"},
    "P-2107": {"fecha": "2026-11-18", "estado": "Entregado", "total": 74900, "direccion": "Avenida 68 # 23-45, casa 3", "ciudad": "Bogotá"},
}


def signed_in(req):
    auth = req.headers.get("authorization", "")
    tok = auth[7:] if auth.startswith("Bearer ") else ""
    return bool(HASH and tok and hashlib.sha256(tok.encode()).hexdigest() == HASH)


def handle(req):
    p = req.path
    if p == "/api/entrar" and req.method == "POST":
        return 401, {"error": "Correo o contraseña incorrectos."}
    if p.startswith("/api/") and p != "/api/ciudades" and not signed_in(req):
        return 401, {"error": "Inicia sesión para continuar."}
    if p == "/api/ciudades":
        return 200, CIUDADES
    if p == "/api/yo":
        return 200, CLIENTE
    if p == "/api/pedidos":
        return 200, [{"id": k, **v} for k, v in pedidos.items()]
    m = re.fullmatch(r"/api/pedidos/(P-\d+)/direccion", p)
    if m and req.method == "PUT":
        ped = pedidos.get(m.group(1))
        d = req.json if isinstance(req.json, dict) else {}
        if not ped:
            return 404, {"error": "No existe ese pedido."}
        if ped["estado"] != "En preparación":
            return 409, {"error": "Ese pedido ya salió; no se puede cambiar la dirección."}
        if len((d.get("direccion") or "").strip()) < 8 or d.get("ciudad") not in CIUDADES:
            return 422, {"error": "Escribe la dirección completa y elige la ciudad."}
        ped["direccion"], ped["ciudad"] = d["direccion"].strip(), d["ciudad"]
        req.note = {"pedido": m.group(1), "direccion": ped["direccion"], "ciudad": ped["ciudad"]}
        return 200, {"ok": True}
    return None
