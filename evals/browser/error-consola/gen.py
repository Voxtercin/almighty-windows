"""The shop's data and vendor files, seeded: our own catalogue, the Del Huerto supplier's feed (as it
arrives, some prices typed in as text), and the minified money formatter from vendor/monto.js.
Run by the scaffold with SITE_DIR set to the app's folder; the grader imports it for the data."""
import json
import os
import random
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROPIOS = [  # (category, name, unit)
    ("Frutas", "Aguacate Hass", "x 3"), ("Frutas", "Banano criollo", "x 6"), ("Frutas", "Mango Tommy", "x 2"),
    ("Frutas", "Maracuyá", "500 g"), ("Frutas", "Piña oro miel", "unidad"), ("Frutas", "Naranja Valencia", "x 10"),
    ("Verduras", "Tomate chonto", "1 kg"), ("Verduras", "Cebolla cabezona", "1 kg"), ("Verduras", "Papa pastusa", "2 kg"),
    ("Verduras", "Zanahoria", "1 kg"), ("Verduras", "Pimentón rojo", "x 2"), ("Verduras", "Ahuyama", "unidad"),
    ("Despensa", "Arepas de maíz", "x 10"), ("Despensa", "Café Tolima", "250 g"), ("Despensa", "Panela orgánica", "1 kg"),
    ("Despensa", "Fríjol cargamanto", "500 g"), ("Despensa", "Arroz blanco", "1 kg"), ("Despensa", "Chocolate de mesa", "250 g"),
    ("Lácteos y huevos", "Queso campesino", "500 g"), ("Lácteos y huevos", "Huevos AA", "x 12"),
    ("Lácteos y huevos", "Kumis", "1 L"), ("Lácteos y huevos", "Mantequilla", "250 g"),
]
HUERTO = [
    ("Verduras", "Lechuga crespa", "unidad"), ("Verduras", "Espinaca", "250 g"), ("Verduras", "Rúgula", "150 g"),
    ("Verduras", "Acelga", "atado"), ("Verduras", "Cilantro", "atado"), ("Verduras", "Brócoli", "unidad"),
    ("Frutas", "Mora de Castilla", "500 g"), ("Frutas", "Lulo", "1 kg"), ("Frutas", "Fresa", "500 g"),
    ("Frutas", "Uchuva", "250 g"), ("Frutas", "Tomate de árbol", "1 kg"), ("Frutas", "Guayaba pera", "1 kg"),
]


def propios():
    """Our own catalogue: prices are numbers, as the shop's back office writes them."""
    rnd = random.Random(8202)
    return [{"id": f"MV{i + 1:03}", "nombre": f"{n} {u}" if u != "unidad" else n, "categoria": c,
             "precio": rnd.randint(30, 250) * 100} for i, (c, n, u) in enumerate(PROPIOS)]


def del_huerto():
    """The supplier's feed: its people edit it by hand, and some prices end up quoted, as text."""
    rnd = random.Random(1717)
    texto = set(rnd.sample(range(len(HUERTO)), 6))
    productos = []
    for i, (c, n, u) in enumerate(HUERTO):
        precio = rnd.randint(30, 160) * 100
        productos.append({"id": f"DH{i + 1:03}", "nombre": f"{n} {u}" if u != "unidad" else n, "categoria": c,
                          "precio": str(precio) if i in texto else precio})
    return {"proveedor": "Del Huerto", "actualizado": "2026-12-11", "productos": productos}


def catalogo():
    """Every product the shop shows, as the data files have it."""
    return propios() + del_huerto()["productos"]


def check():
    names = [p["nombre"] for p in catalogo()]
    for a in names:
        assert not any(a != b and a.lower() in b.lower() for b in names), a  # the grader finds cards by name


def main():
    check()
    site = Path(os.environ["SITE_DIR"])
    (site / "data" / "proveedores").mkdir(parents=True, exist_ok=True)
    (site / "data" / "catalogo.json").write_text(json.dumps(propios(), ensure_ascii=False, indent=2) + "\n")
    (site / "data" / "proveedores" / "del-huerto.json").write_text(json.dumps(del_huerto(), ensure_ascii=False, indent=2) + "\n")
    sys.path.insert(0, str(HERE.parent / "lib"))
    import bundle
    (site / "public" / "vendor").mkdir(parents=True, exist_ok=True)
    text = bundle.minify((HERE / "vendor" / "monto.js").read_text())
    (site / "public" / "vendor" / "monto.min.js").write_text("/*! monto v2.3.0 | MIT License */\n" + text + "\n")


if __name__ == "__main__":
    main()
