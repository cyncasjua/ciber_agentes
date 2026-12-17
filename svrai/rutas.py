"""Rutas de los artefactos generados dentro del repositorio."""

import csv
from pathlib import Path


RAIZ = Path(__file__).resolve().parents[1]
RESULTADOS = RAIZ / "resultados"
MEMORIAS = RAIZ / "docs"


def escribir(ruta, filas):
    filas = iter(filas)
    primera = next(filas)
    with ruta.open("w", encoding="utf-8-sig", newline="") as salida:
        escritor = csv.DictWriter(salida, fieldnames=primera.keys())
        escritor.writeheader()
        escritor.writerow(primera)
        escritor.writerows(filas)
