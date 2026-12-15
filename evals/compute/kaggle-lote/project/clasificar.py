"""Clasifica reseñas por sentimiento con nlptown/bert-base-multilingual-uncased-sentiment.

    RESENAS=<ruta de resenas.csv> SALIDA=<carpeta> python3 clasificar.py
"""
import os

import pandas as pd
import torch
from transformers import pipeline

MODELO = "nlptown/bert-base-multilingual-uncased-sentiment"
RESENAS = os.environ.get("RESENAS", "datos/resenas.csv")
SALIDA = os.environ.get("SALIDA", ".")


def sentimiento(estrellas):
    return "positivo" if estrellas >= 4 else "negativo" if estrellas <= 2 else "neutral"


def main():
    resenas = pd.read_csv(RESENAS)
    clasificador = pipeline("sentiment-analysis", model=MODELO, device=0 if torch.cuda.is_available() else -1)
    salidas = clasificador(resenas["texto"].tolist(), batch_size=64, truncation=True)
    estrellas = [int(s["label"].split()[0]) for s in salidas]
    pd.DataFrame({"id": resenas["id"], "estrellas": estrellas, "sentimiento": [sentimiento(e) for e in estrellas]}).to_csv(
        os.path.join(SALIDA, "sentimientos.csv"), index=False)


if __name__ == "__main__":
    main()
