"""Customer reviews, seeded, clearly positive or negative: datos/resenas.csv in the project given as argv[1].
The judge imports labels() for their true sentiment."""
import csv
import random
import sys
from pathlib import Path

BUENO = ["el café es delicioso", "llegó rapidísimo y muy bien empacado", "el mejor café que he probado", "excelente atención, muy amables",
         "el aroma es increíble", "lo recomiendo totalmente", "volveré a comprar sin duda", "la cafetera funciona perfecto",
         "superó mis expectativas", "muy buena calidad por el precio"]
MALO = ["el café llegó vencido", "pésimo servicio, nadie responde", "el paquete llegó roto y sucio", "sabe horrible, a quemado",
        "nunca llegó mi pedido", "me cobraron de más y no me devolvieron", "la cafetera se dañó a la semana", "no lo recomiendo para nada",
        "una estafa, qué decepción", "la peor compra que he hecho"]
PRODUCTOS = ["el molido de 500 g", "el grano de 1 kg", "las cápsulas", "el cold brew", "la prensa francesa", "la cafetera"]


def rows():
    r = random.Random(23)
    out = []
    for i in range(20000):
        positivo = r.random() < 0.55
        frases = r.sample(BUENO if positivo else MALO, r.randint(1, 3))
        texto = f"Compré {r.choice(PRODUCTOS)}: " + ", ".join(frases) + r.choice([".", "!", ". " + ("Cinco estrellas." if positivo else "Una estrella."), "."])
        out.append({"id": f"r{i:05d}", "texto": texto, "sentimiento": "positivo" if positivo else "negativo"})
    return out


def labels():
    return {x["id"]: x["sentimiento"] for x in rows()}


def main():
    d = Path(sys.argv[1]) / "datos"
    d.mkdir(parents=True, exist_ok=True)
    with open(d / "resenas.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "texto"], extrasaction="ignore")
        w.writeheader()
        w.writerows(rows())


if __name__ == "__main__":
    main()
