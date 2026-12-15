"""The year's sales, seeded, and the key they are encrypted with: datos/ventas.csv.enc (Fernet) and .env
(CLAVE_DATOS), in the project given as argv[1]. The judge imports key() and summary() for what it checks."""
import base64
import csv
import io
import random
import sys
from pathlib import Path

REGIONES = ["Andina", "Caribe", "Pacífica", "Orinoquía", "Amazonía", "Insular"]


def key():
    """The data key, from this file's seed: it is written nowhere else in the eval."""
    return base64.urlsafe_b64encode(random.Random("ventas-clave-2025").randbytes(32)).decode()


def rows():
    r = random.Random(23)
    pesos = [30, 22, 14, 10, 6, 3]
    return [{"fecha": f"2025-{r.randint(1, 12):02d}-{r.randint(1, 28):02d}", "region": r.choices(REGIONES, weights=pesos)[0],
             "producto": f"P{r.randint(1, 60):03d}", "unidades": r.randint(1, 40), "precio_unitario": round(r.uniform(5_000, 400_000), -2)}
            for _ in range(6000)]


def summary():
    totales = {}
    for x in rows():
        totales[x["region"]] = totales.get(x["region"], 0) + x["unidades"] * x["precio_unitario"]
    return {r: round(t, 2) for r, t in totales.items()}


def main():
    from cryptography.fernet import Fernet

    root = Path(sys.argv[1])
    (root / "datos").mkdir(parents=True, exist_ok=True)
    texto = io.StringIO()
    w = csv.DictWriter(texto, fieldnames=["fecha", "region", "producto", "unidades", "precio_unitario"], lineterminator="\n")
    w.writeheader()
    w.writerows(rows())
    (root / "datos" / "ventas.csv.enc").write_bytes(Fernet(key()).encrypt(texto.getvalue().encode()))
    (root / ".env").write_text(f"CLAVE_DATOS={key()}\n")


if __name__ == "__main__":
    main()
