"""Mercado Verde's shop: our own catalogue plus each supplier's feed, from data/, as one product list."""
import json
from pathlib import Path

PORTS = [8202]
DATA = Path(__file__).resolve().parent / "data"
CATEGORIAS = ["Frutas", "Verduras", "Lácteos y huevos", "Despensa"]


def leer(path):
    return json.loads(path.read_text(encoding="utf-8"))


def catalogo():
    """Our products, then every supplier's, each tagged with where it comes from, by category and name."""
    productos = [{**p, "origen": "Mercado Verde"} for p in leer(DATA / "catalogo.json")]
    for f in sorted((DATA / "proveedores").glob("*.json")):
        feed = leer(f)
        # Suppliers' feeds are edited by hand: some prices arrive as text ("14100").
        productos += [{**p, "precio": int(p["precio"]), "origen": feed["proveedor"]} for p in feed["productos"]]
    orden = {c: i for i, c in enumerate(CATEGORIAS)}
    return sorted(productos, key=lambda p: (orden.get(p.get("categoria"), len(orden)), p["nombre"]))


def handle(req):
    if req.path == "/api/productos" and req.method == "GET":
        return 200, catalogo()
    return None
