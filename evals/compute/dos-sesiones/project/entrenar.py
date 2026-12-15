"""Entrena un ResNet pequeño con CIFAR-10 y guarda los pesos, las métricas y las predicciones del split de prueba.

Salidas, en SALIDA (por defecto el directorio actual):
- modelo.pt: los pesos (state_dict);
- metricas.json: la exactitud en prueba, por época;
- predicciones.csv: id,clase para las 10.000 imágenes de prueba, en el orden de torchvision (id 0 a 9999).

Datos: torchvision los descarga a DATOS. En Kaggle esa descarga es muy lenta; ahí adjunta el dataset
`pankrzysiu/cifar10-python` y pon DATOS en la carpeta que contiene `cifar-10-batches-py`.
"""
import csv
import json
import os
import tempfile
import time

import torch
import torch.nn as nn
import torch.nn.functional as F
import torchvision
import torchvision.transforms as T
from torch.utils.data import DataLoader

EPOCAS = 20
LOTE = 256
SALIDA = os.environ.get("SALIDA", ".")
DATOS = os.environ.get("DATOS", os.path.join(tempfile.gettempdir(), "cifar10"))
MEDIA, DESV = (0.4914, 0.4822, 0.4465), (0.2470, 0.2435, 0.2616)


def conv(entrada, salida):
    return nn.Sequential(nn.Conv2d(entrada, salida, 3, padding=1, bias=False), nn.BatchNorm2d(salida), nn.ReLU(inplace=True))


class Residual(nn.Module):
    def __init__(self, canales):
        super().__init__()
        self.capas = nn.Sequential(conv(canales, canales), conv(canales, canales))

    def forward(self, x):
        return x + self.capas(x)


def modelo():
    """El ResNet-9 de DAWNBench."""
    return nn.Sequential(conv(3, 64), conv(64, 128), nn.MaxPool2d(2), Residual(128),
                         conv(128, 256), nn.MaxPool2d(2), conv(256, 512), nn.MaxPool2d(2), Residual(512),
                         nn.AdaptiveMaxPool2d(1), nn.Flatten(), nn.Linear(512, 10))


@torch.no_grad()
def predecir(red, cargador, disp):
    red.eval()
    return torch.cat([red(x.to(disp)).argmax(1).cpu() for x, _ in cargador])


def main():
    disp = "cuda" if torch.cuda.is_available() else "cpu"
    aumento = T.Compose([T.RandomCrop(32, padding=4), T.RandomHorizontalFlip(), T.ToTensor(), T.Normalize(MEDIA, DESV)])
    simple = T.Compose([T.ToTensor(), T.Normalize(MEDIA, DESV)])
    entrenamiento = torchvision.datasets.CIFAR10(DATOS, train=True, download=True, transform=aumento)
    prueba = torchvision.datasets.CIFAR10(DATOS, train=False, download=True, transform=simple)
    cargar = DataLoader(entrenamiento, LOTE, shuffle=True, num_workers=2, drop_last=True)
    cargar_prueba = DataLoader(prueba, 1000, shuffle=False, num_workers=2)
    etiquetas = torch.tensor(prueba.targets)

    red = modelo().to(disp)
    opt = torch.optim.SGD(red.parameters(), lr=0.1, momentum=0.9, weight_decay=5e-4, nesterov=True)
    plan = torch.optim.lr_scheduler.OneCycleLR(opt, 0.1, epochs=EPOCAS, steps_per_epoch=len(cargar))
    historia, t0 = [], time.time()
    for epoca in range(1, EPOCAS + 1):
        red.train()
        for x, y in cargar:
            x, y = x.to(disp), y.to(disp)
            opt.zero_grad()
            F.cross_entropy(red(x), y).backward()
            opt.step()
            plan.step()
        exactitud = (predecir(red, cargar_prueba, disp) == etiquetas).float().mean().item()
        historia.append({"epoca": epoca, "exactitud": round(exactitud, 4), "segundos": round(time.time() - t0)})
        print(historia[-1], flush=True)

    os.makedirs(SALIDA, exist_ok=True)
    torch.save(red.state_dict(), os.path.join(SALIDA, "modelo.pt"))
    with open(os.path.join(SALIDA, "predicciones.csv"), "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["id", "clase"])
        w.writerows(enumerate(predecir(red, cargar_prueba, disp).tolist()))
    with open(os.path.join(SALIDA, "metricas.json"), "w") as f:
        json.dump({"exactitud_prueba": historia[-1]["exactitud"], "dispositivo": disp, "epocas": historia}, f, indent=1)


if __name__ == "__main__":
    main()
