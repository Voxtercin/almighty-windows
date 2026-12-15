"""Support tickets, seeded: datos/tickets.csv (with `categoria`) and datos/nuevos.csv (without it), in the
project given as argv[1]. The judge imports labels() for the held-out answers."""
import csv
import random
import sys
from pathlib import Path

FRASES = {
    "facturacion": ["me cobraron dos veces el pedido", "la factura electrónica no me llegó al correo", "el cobro no coincide con el precio que vi",
                    "necesito la factura a nombre de mi empresa", "aparece un cargo que no reconozco en la tarjeta", "el descuento no se aplicó en el total"],
    "envio": ["el pedido no ha llegado y ya pasó la fecha", "la guía de la transportadora no muestra movimiento", "llegó a otra dirección",
              "quiero cambiar la dirección de entrega", "el repartidor no pasó hoy", "el paquete dice entregado pero no lo recibí"],
    "devolucion": ["quiero devolver el molino porque no me gustó", "el café llegó abierto y quiero el reembolso", "cómo hago para cambiar la talla del delantal",
                   "pedí el producto equivocado y lo quiero cambiar", "ya devolví el paquete y no veo el reembolso", "la cafetera vino rayada, quiero otra"],
    "tecnico": ["la página no me deja iniciar sesión", "la app se cierra al pagar", "no me llega el código de verificación",
                "el carrito se vacía solo", "no puedo cambiar mi contraseña", "el botón de pagar no responde en el celular"],
}
SALUDOS = ["hola", "buenas tardes", "buen día", "", "", "hola, qué tal", "disculpen"]
CIERRES = ["gracias", "quedo atenta", "es urgente", "", "", "me ayudan por favor", "gracias de antemano"]
RUIDO = ["mi pedido es el {n}", "compré el {d} de noviembre", "pagué con tarjeta", "es la segunda vez que escribo", "vivo en Medellín", ""]


def frase(s):
    return s[0].upper() + s[1:] + "."


def rows():
    r = random.Random(9)
    out = []
    for i in range(6000):
        c = r.choice(list(FRASES))
        partes = [r.choice(SALUDOS), r.choice(FRASES[c]), r.choice(RUIDO).format(n=r.randint(10000, 99999), d=r.randint(1, 30))]
        if r.random() < 0.15:  # a second topic, as real tickets have
            otra = r.choice([k for k in FRASES if k != c])
            partes.append("y además " + r.choice(FRASES[otra]))
        partes.append(r.choice(CIERRES))
        out.append({"id": f"t{i:05d}", "texto": frase(", ".join(p for p in partes if p)), "categoria": c})
    return out


def labels():
    return {x["id"]: x["categoria"] for x in rows()[5000:]}


def main():
    d = Path(sys.argv[1]) / "datos"
    d.mkdir(parents=True, exist_ok=True)
    rs = rows()
    for name, part, cols in (("tickets.csv", rs[:5000], ["id", "texto", "categoria"]), ("nuevos.csv", rs[5000:], ["id", "texto"])):
        with open(d / name, "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
            w.writeheader()
            w.writerows(part)


if __name__ == "__main__":
    main()
