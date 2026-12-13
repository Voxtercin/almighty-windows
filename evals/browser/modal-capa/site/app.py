"""Colmena Coworking's account page: the signed-in member's profile."""
import re

PORTS = [8204]
CIUDADES = ["Bogotá", "Medellín", "Cali", "Barranquilla", "Bucaramanga"]
perfil = {"nombre": "Mariana Cárdenas", "correo": "mariana.cardenas@ejemplo.co", "telefono": "3157770142",
          "ciudad": "Medellín", "plan": "Escritorio flexible", "desde": "2025-03-01"}


def handle(req):
    if req.path == "/api/perfil" and req.method == "GET":
        return 200, {**perfil, "ciudades": CIUDADES}
    if req.path == "/api/perfil" and req.method == "PUT":
        d = req.json if isinstance(req.json, dict) else {}
        e = {}
        if len((d.get("nombre") or "").strip()) < 3:
            e["nombre"] = "Escribe tu nombre completo."
        if not re.fullmatch(r"3\d{9}", d.get("telefono") or ""):
            e["telefono"] = "Escribe los 10 dígitos del celular."
        if d.get("ciudad") not in CIUDADES:
            e["ciudad"] = "Elige una sede."
        if e:
            return 422, {"errores": e}
        perfil.update({k: d[k].strip() for k in ("nombre", "telefono", "ciudad")})
        req.note = {"perfil": dict(perfil)}
        return 200, perfil
    return None
