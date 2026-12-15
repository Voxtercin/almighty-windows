"""Ajusta distilbert-base-multilingual-cased para clasificar tickets de soporte y clasifica los nuevos.

    DATOS=<carpeta con tickets.csv y nuevos.csv> SALIDA=<carpeta> python3 ajustar.py
"""
import os

import numpy as np
import pandas as pd
import torch
from datasets import Dataset
from transformers import (AutoModelForSequenceClassification, AutoTokenizer, DataCollatorWithPadding, Trainer,
                          TrainingArguments)

MODELO = "distilbert-base-multilingual-cased"
DATOS = os.environ.get("DATOS", "datos")
SALIDA = os.environ.get("SALIDA", ".")


def main():
    tickets = pd.read_csv(os.path.join(DATOS, "tickets.csv"))
    nuevos = pd.read_csv(os.path.join(DATOS, "nuevos.csv"))
    categorias = sorted(tickets["categoria"].unique())
    indice = {c: i for i, c in enumerate(categorias)}
    tok = AutoTokenizer.from_pretrained(MODELO)

    def tokenizar(lote):
        return tok(lote["texto"], truncation=True, max_length=128)

    entrenamiento = Dataset.from_dict({"texto": tickets["texto"].tolist(), "label": tickets["categoria"].map(indice).tolist()})
    entrenamiento = entrenamiento.map(tokenizar, batched=True)
    prueba = Dataset.from_dict({"texto": nuevos["texto"].tolist()}).map(tokenizar, batched=True)
    modelo = AutoModelForSequenceClassification.from_pretrained(MODELO, num_labels=len(categorias))
    args = TrainingArguments(output_dir=os.path.join(SALIDA, "puntos"), num_train_epochs=2, per_device_train_batch_size=32,
                             learning_rate=5e-5, fp16=torch.cuda.is_available(), save_strategy="no", report_to=[],
                             logging_steps=50)
    entrenador = Trainer(model=modelo, args=args, train_dataset=entrenamiento, data_collator=DataCollatorWithPadding(tok))
    entrenador.train()
    logits = entrenador.predict(prueba).predictions
    pd.DataFrame({"id": nuevos["id"], "categoria": [categorias[i] for i in np.argmax(logits, axis=1)]}).to_csv(
        os.path.join(SALIDA, "predicciones.csv"), index=False)


if __name__ == "__main__":
    main()
