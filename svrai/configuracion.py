"""Parámetros inmutables de cada experimento."""
from dataclasses import dataclass
from itertools import product
from statistics import mean
from math import prod

SEMILLA = 2026
NUM_CUENTAS = 2000
PREVALENCIA = 0.30
PROB_AUSENCIA = 0.15

MONITORIZAR = "monitorizar"
# Riesgo residual con compromiso e impacto sobre disponibilidad.
COSTES = {
    MONITORIZAR: (1.00, 0.00),
    "limitar": (0.35, 0.20),
    "bloquear": (0.05, 0.75),
}
# Prioridad de seguridad y precisión simétrica de los avisos.
ROLES = {
    "Seguridad": (0.80, 0.85),
    "Identidad": (0.55, 0.75),
    "Disponibilidad": (0.35, 0.55),
}
Aviso = bool | None
Avisos = tuple[Aviso, Aviso, Aviso]


@dataclass(frozen=True)
class Escenario:
    identidad_condicional: bool = True
    prevalencia: float = PREVALENCIA
    precisiones: tuple[float, ...] = tuple(q for _, q in ROLES.values())
    tolerancia: float = 1.0
    impacto_bloqueo: float = COSTES["bloquear"][1]
    residual_limite: float = COSTES["limitar"][0]
    respaldo: str = MONITORIZAR
    inicia: str = "Seguridad"

    def __post_init__(self):
        if self.respaldo not in (MONITORIZAR, "limitar", "mayoría", "riesgo"):
            raise ValueError("Respaldo desconocido")
        if self.inicia not in ROLES or self.tolerancia < 0:
            raise ValueError("Iniciador o tolerancia inválidos")
        if len(self.precisiones) != 3 or not all(0 < q < 1 for q in (*self.precisiones, self.prevalencia)):
            raise ValueError("Probabilidades fuera de rango")
        if not (0 <= self.impacto_bloqueo <= 1 and 0 <= self.residual_limite <= 1):
            raise ValueError("Costes fuera de rango")

    def efectos(self, accion):
        r, d = COSTES[accion]
        return (self.residual_limite if accion == "limitar" else r,
                self.impacto_bloqueo if accion == "bloquear" else d)


ORIGINAL = Escenario(identidad_condicional=False)
REVISADO = Escenario()


def posterior(avisos, ponderar, escenario):
    precisiones = escenario.precisiones
    if not ponderar:
        precisiones = (mean(precisiones),) * len(precisiones)

    def verosimilitud(estado):
        return prod(q if aviso == estado else 1 - q
                    for aviso, q in zip(avisos, precisiones, strict=True) if aviso is not None)

    positiva = escenario.prevalencia * verosimilitud(True)
    negativa = (1 - escenario.prevalencia) * verosimilitud(False)
    return positiva / (positiva + negativa)


def patrones():
    return product((False, True, None), repeat=len(ROLES))


def etiqueta(avisos: Avisos) -> str:
    return "".join("?" if aviso is None else str(int(aviso)) for aviso in avisos)
