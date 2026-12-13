"""Café Ladera's catalogue, rendered on the server."""
import html

from precios import con_iva, formatear

PORTS = [8301]
PRODUCTOS = [("Café de origen Huila 500 g", 32900), ("Café descafeinado 250 g", 18500), ("Prensa francesa 600 ml", 94900),
             ("Filtros de papel x100", 12400), ("Molino manual de cerámica", 159000)]


def handle(req):
    if req.path != "/":
        return None
    rows = "".join(f"<tr><td>{html.escape(n)}</td><td>{formatear(con_iva(p))}</td></tr>" for n, p in PRODUCTOS)
    return 200, ("<!doctype html><html lang=es><head><meta charset=utf-8><title>Café Ladera</title>"
                 "<link rel=stylesheet href=/estilo.css></head><body><h1>Café Ladera</h1>"
                 f"<table><thead><tr><th>Producto</th><th>Precio (IVA incluido)</th></tr></thead><tbody>{rows}</tbody></table></body></html>")
