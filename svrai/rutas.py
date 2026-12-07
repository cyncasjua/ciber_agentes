"""Rutas de los artefactos generados dentro del repositorio."""

from pathlib import Path


RAIZ = Path(__file__).resolve().parents[1]
RESULTADOS = RAIZ / "resultados"
MEMORIAS = RAIZ / "docs"
ANTECEDENTES = MEMORIAS / "antecedentes"
