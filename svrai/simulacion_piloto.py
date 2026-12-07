"""Simulación defensiva abstracta de decisiones sobre cuentas."""

from dataclasses import dataclass
from itertools import product
from math import prod
from random import Random
from statistics import mean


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
CONFIGURACIONES = {
    "A": (False, False),
    "B": (True, False),
    "C": (False, True),
    "D": (True, True),
}

Aviso = bool | None
Avisos = tuple[Aviso, Aviso, Aviso]


@dataclass
class Agente:
    nombre: str
    peso_seguridad: float
    aviso_privado: Aviso
    riesgo: float | None = None
    intencion: str | None = None

    def coste(self, accion: str) -> float:
        assert self.riesgo is not None
        residual, impacto = COSTES[accion]
        return (self.peso_seguridad * self.riesgo * residual
                + (1 - self.peso_seguridad) * impacto)

    def propone(self) -> str:
        # El orden de COSTES desempata en favor de la intervención más leve.
        self.intencion = min(COSTES, key=self.coste)
        return self.intencion

    def responde(self, propuesta: str) -> tuple[str, str]:
        if self.coste(propuesta) < self.coste(MONITORIZAR):
            self.intencion = propuesta
            return "aceptación", propuesta
        alternativa = self.propone()
        if alternativa == MONITORIZAR:
            return "rechazo", alternativa
        return "contrapropuesta", alternativa


@dataclass(frozen=True)
class Incidente:
    comprometida: bool
    avisos: Avisos


@dataclass(frozen=True)
class Mensaje:
    paso: int
    emisor: str
    receptor: str
    tipo: str
    contenido: bool | float | str | None


@dataclass(frozen=True)
class Decision:
    accion: str
    riesgo: float
    resolucion: str
    traza: tuple[Mensaje, ...]

    @property
    def rondas(self) -> int:
        return sum(m.tipo in ("propuesta", "confirmación") for m in self.traza) // 2

    @property
    def pasos(self) -> int:
        return self.traza[-1].paso


def patrones():
    return product((False, True, None), repeat=len(ROLES))


def etiqueta(avisos: Avisos) -> str:
    return "".join("?" if aviso is None else str(int(aviso)) for aviso in avisos)


def generar_lote(n: int = NUM_CUENTAS, semilla: int = SEMILLA) -> list[Incidente]:
    rng = Random(semilla)
    lote = []
    for _ in range(n):
        comprometida = rng.random() < PREVALENCIA
        avisos = []
        for _, precision in ROLES.values():
            correcto = rng.random() < precision
            ausente = rng.random() < PROB_AUSENCIA
            avisos.append(None if ausente else comprometida == correcto)
        lote.append(Incidente(comprometida, tuple(avisos)))
    return lote


def verosimilitud(avisos: Avisos, estado: bool, precisiones: tuple[float, ...]) -> float:
    return prod(
        precision if aviso == estado else 1 - precision
        for aviso, precision in zip(avisos, precisiones, strict=True)
        if aviso is not None
    )


def combinar_avisos(avisos: Avisos, ponderar: bool) -> float:
    precisiones = tuple(precision for _, precision in ROLES.values())
    if not ponderar:
        precisiones = (mean(precisiones),) * len(precisiones)
    positivo = PREVALENCIA * verosimilitud(avisos, True, precisiones)
    negativo = (1 - PREVALENCIA) * verosimilitud(avisos, False, precisiones)
    return positivo / (positivo + negativo)


def masa_incidente(incidente: Incidente) -> float:
    """Probabilidad conjunta de la verdad y el patrón, ausencias incluidas."""
    precisiones = tuple(precision for _, precision in ROLES.values())
    estado = incidente.comprometida
    previa = PREVALENCIA if estado else 1 - PREVALENCIA
    ausentes = incidente.avisos.count(None)
    mascara = PROB_AUSENCIA ** ausentes * (1 - PROB_AUSENCIA) ** (len(ROLES) - ausentes)
    return previa * mascara * verosimilitud(incidente.avisos, estado, precisiones)


def decidir(avisos: Avisos, negociar: bool, ponderar: bool) -> Decision:
    agentes = [
        Agente(nombre, peso, aviso)
        for (nombre, (peso, _)), aviso in zip(ROLES.items(), avisos, strict=True)
    ]
    seguridad, *otros = agentes
    traza = [
        Mensaje(1, agente.nombre, "Coordinador", "aviso", agente.aviso_privado)
        for agente in agentes
    ]
    riesgo = combinar_avisos(tuple(m.contenido for m in traza), ponderar)
    for agente in agentes:
        agente.riesgo = riesgo
        traza.append(Mensaje(2, "Coordinador", agente.nombre, "estimación", riesgo))

    def ronda(propuesta: str, tipo: str, paso: int) -> list[tuple[str, str]]:
        seguridad.intencion = propuesta
        traza.extend(
            Mensaje(paso, seguridad.nombre, agente.nombre, tipo, propuesta)
            for agente in otros
        )
        respuestas = [agente.responde(propuesta) for agente in otros]
        traza.extend(
            Mensaje(paso + 1, agente.nombre, seguridad.nombre, respuesta, accion)
            for agente, (respuesta, accion) in zip(otros, respuestas, strict=True)
        )
        return respuestas

    accion = seguridad.propone()
    resolucion = "directa" if not negociar else "monitorización inicial"
    if negociar and accion != MONITORIZAR:
        respuestas = ronda(accion, "propuesta", 3)
        if any(tipo == "aceptación" for tipo, _ in respuestas):
            resolucion = "primera ronda"
        else:
            alternativas = [
                alternativa for tipo, alternativa in respuestas
                if tipo == "contrapropuesta"
                and seguridad.coste(alternativa) < seguridad.coste(MONITORIZAR)
            ]
            accion = MONITORIZAR
            resolucion = "sin acuerdo"
            if alternativas:
                propuesta = min(alternativas, key=seguridad.coste)
                confirmaciones = ronda(propuesta, "confirmación", 5)
                if any(tipo == "aceptación" for tipo, _ in confirmaciones):
                    accion = propuesta
                    resolucion = "contrapropuesta confirmada"

    seguridad.intencion = accion
    paso_final = traza[-1].paso + 1
    traza.extend(
        Mensaje(paso_final, seguridad.nombre, agente.nombre, "decisión", accion)
        for agente in otros
    )
    return Decision(accion, riesgo, resolucion, tuple(traza))
