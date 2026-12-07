"""Juego defensivo por turnos sobre estados y señales ficticias."""

from dataclasses import dataclass
from enum import IntEnum
from math import isclose
from random import Random
from statistics import mean

from svrai.simulacion_piloto import (
    CONFIGURACIONES, COSTES, MONITORIZAR, PREVALENCIA, PROB_AUSENCIA, ROLES,
    Agente, Aviso, Avisos, verosimilitud,
)


TURNOS = 5
SEMILLA_TEMPORAL = 2026
EPISODIOS = 2000
TOLERANCIA = 0.06

# Probabilidades sintéticas de contener y de avanzar un nivel si sigue activo.
DINAMICA = {
    MONITORIZAR: (0.03, 0.82),
    "limitar": (0.32, 0.51),
    "bloquear": (0.72, 0.18),
}


class Fase(IntEnum):
    SANA = 0
    INDICIO = 1
    PRESION = 2
    CRITICA = 3
    IMPACTO = 4
    CONTENIDA = 5


CARGA = {Fase.INDICIO: 0.10, Fase.PRESION: 0.30,
         Fase.CRITICA: 0.65, Fase.IMPACTO: 1.00}


@dataclass(frozen=True)
class AzarTurno:
    informes: tuple[tuple[float, float], ...]
    contencion: float
    avance: float


@dataclass(frozen=True)
class Episodio:
    amenaza: bool
    azar: tuple[AzarTurno, ...]


@dataclass(frozen=True)
class Intervencion:
    turno: int
    paso: int
    emisor: str
    receptores: tuple[str, ...]
    tipo: str
    accion: str
    texto: str


@dataclass(frozen=True)
class Turno:
    numero: int
    fase_inicial: Fase
    fase_final: Fase
    avisos: Avisos
    previa: float
    riesgo: float
    accion: str
    movimiento_adversario: str
    dano: float
    impacto_servicio: float
    resolucion: str
    dialogo: tuple[Intervencion, ...]

    @property
    def mensajes(self) -> int:
        return sum(len(m.receptores) for m in self.dialogo)


def crear_episodios(n: int = EPISODIOS, semilla: int = SEMILLA_TEMPORAL) -> list[Episodio]:
    rng = Random(semilla)
    episodios = []
    for _ in range(n):
        amenaza = rng.random() < PREVALENCIA
        azar = tuple(
            AzarTurno(tuple((rng.random(), rng.random()) for _ in ROLES),
                      rng.random(), rng.random())
            for _ in range(TURNOS)
        )
        episodios.append(Episodio(amenaza, azar))
    return episodios


@dataclass
class AdversarioSimulado:
    fase: Fase

    @property
    def activo(self) -> bool:
        return self.fase in CARGA

    def avanzar(self, control: str, azar: AzarTurno) -> tuple[str, float]:
        """Realiza un movimiento en el juego y devuelve su resultado y daño."""
        if not self.activo:
            return "inactivo", 0.0
        contencion, avance = DINAMICA[control]
        if azar.contencion < contencion:
            self.fase = Fase.CONTENIDA
            return "actividad contenida", 0.0
        movimiento = "mantiene presión"
        if azar.avance < avance and self.fase < Fase.IMPACTO:
            self.fase = Fase(self.fase + 1)
            movimiento = "aumenta presión"
        residual, _ = COSTES[control]
        return movimiento, CARGA[self.fase] * residual


class Defensor(Agente):
    """Un rol conserva sus informes, su creencia y el último compromiso."""

    def __init__(self, nombre):
        peso, self.precision = ROLES[nombre]
        super().__init__(nombre, peso, None)
        self.historial: list[tuple[Aviso, float, str]] = []
        self.compromiso = MONITORIZAR

    def observar(self, activo: bool, ruido: tuple[float, float]):
        exactitud, ausencia = ruido
        self.aviso_privado = None if ausencia < PROB_AUSENCIA else activo == (
            exactitud < self.precision
        )

    def comprometer(self, accion: str):
        self.compromiso = accion
        self.historial.append((self.aviso_privado, self.riesgo, accion))

    def alegato(self, accion: str, favorita: str) -> str:
        if accion == favorita:
            return f"{self.argumento(accion)} Apoyo {accion}, con coste {self.coste(accion):.3f}."
        return (f"{self.argumento(accion)} Prefiero {favorita}: "
                f"coste {self.coste(favorita):.3f} frente a {self.coste(accion):.3f}.")

    def votar(self, propuesta: str, favorita: str, tolerancia: float) -> tuple[bool, float]:
        sobrecoste = self.coste(propuesta) - self.coste(favorita)
        acepta = sobrecoste <= tolerancia or isclose(sobrecoste, tolerancia, abs_tol=1e-12)
        self.intencion = propuesta if acepta else favorita
        return acepta, sobrecoste

    def contraproponer(self, propuesta: str, tratadas: set[str]) -> str | None:
        coste_propuesta = self.coste(propuesta)
        opciones = (accion for accion in COSTES if accion not in tratadas
                    and self.coste(accion) < coste_propuesta)
        return min(opciones, key=self.coste, default=None)


class Seguridad(Defensor):
    def __init__(self):
        super().__init__("Seguridad")

    def argumento(self, accion: str) -> str:
        residual, _ = COSTES[accion]
        return f"Estimo riesgo {self.riesgo:.1%} y residual {residual:.0%} con {accion}."


class Identidad(Defensor):
    def __init__(self):
        super().__init__("Identidad")

    def argumento(self, accion: str) -> str:
        aviso = "ausente" if self.aviso_privado is None else (
            "positivo" if self.aviso_privado else "negativo"
        )
        return f"Mi informe es {aviso}. Valoro el riesgo de restringir una cuenta legítima."


class Disponibilidad(Defensor):
    def __init__(self):
        super().__init__("Disponibilidad")

    def argumento(self, accion: str) -> str:
        _, impacto = COSTES[accion]
        return f"El impacto de {accion} sobre el servicio es {impacto:.0%}."


def posterior(avisos: Avisos, previa: float, ponderar: bool) -> float:
    precisiones = tuple(precision for _, precision in ROLES.values())
    if not ponderar:
        precisiones = (mean(precisiones),) * len(precisiones)
    peso_activo = previa * verosimilitud(avisos, True, precisiones)
    peso_inactivo = (1 - previa) * verosimilitud(avisos, False, precisiones)
    return peso_activo / (peso_activo + peso_inactivo)


def resolver(defensores: tuple[Defensor, ...], negociar: bool, anunciar):
    seguridad, identidad, disponibilidad = defensores
    favorita = {agente.nombre: agente.propone() for agente in defensores}
    inicial = favorita[seguridad.nombre]
    if not negociar:
        return inicial, "directa"

    def ronda(proponente, paso, confirmar):
        propuesta = favorita[proponente.nombre]
        interlocutores = [agente for agente in defensores if agente is not proponente]
        anunciar(paso, proponente.nombre, tuple(a.nombre for a in interlocutores),
                 "contrapropuesta" if confirmar else "propuesta", propuesta,
                 proponente.alegato(propuesta, propuesta))
        disidentes = []
        for agente in interlocutores:
            preferida = favorita[agente.nombre]
            sobrecoste = agente.coste(propuesta) - agente.coste(preferida)
            acepta = (sobrecoste <= TOLERANCIA if confirmar else propuesta == preferida)
            agente.intencion = propuesta if acepta else preferida
            destinatarios = tuple(a.nombre for a in defensores if a is not agente)
            anunciar(paso + 1, agente.nombre, destinatarios,
                     "cede" if acepta and sobrecoste > 0 else
                     "acepta" if acepta else "objeta",
                     agente.intencion,
                     agente.alegato(propuesta, preferida))
            if not acepta:
                disidentes.append(agente)
        return propuesta, disidentes

    propuesta, disidentes = ronda(seguridad, 3, False)
    if len(disidentes) < 2:
        return propuesta, "mayoría inicial"
    # Las dos objeciones habilitan una réplica. Identidad toma la iniciativa
    # en turnos impares y Disponibilidad en los pares.
    portavoz = identidad if len(seguridad.historial) % 2 == 0 else disponibilidad
    propuesta, disidentes = ronda(portavoz, 5, True)
    if len(disidentes) < 2:
        return propuesta, "contrapropuesta aprobada"
    return seguridad.compromiso, "desacuerdo: continúa el control anterior"


def simular(episodio: Episodio, config: str) -> tuple[Turno, ...]:
    negociar, ponderar = CONFIGURACIONES[config]
    adversario = AdversarioSimulado(Fase.INDICIO if episodio.amenaza else Fase.SANA)
    defensores = Seguridad(), Identidad(), Disponibilidad()
    nombres = tuple(agente.nombre for agente in defensores)
    previa = PREVALENCIA
    turnos = []
    for numero, azar in enumerate(episodio.azar, 1):
        fase = adversario.fase
        dialogo = []

        def anunciar(paso, emisor, receptores, tipo, accion, texto):
            dialogo.append(Intervencion(numero, paso, emisor, receptores, tipo, accion, texto))

        for agente, ruido in zip(defensores, azar.informes, strict=True):
            agente.observar(adversario.activo, ruido)
            texto = {True: "positivo", False: "negativo", None: "ausente"}[agente.aviso_privado]
            anunciar(1, agente.nombre, ("Coordinador",), "informe", "", texto)
        avisos = tuple(a.aviso_privado for a in defensores)
        riesgo = posterior(avisos, previa, ponderar)
        anunciar(2, "Coordinador", nombres, "estimación", "", f"{riesgo:.1%}")
        for agente in defensores:
            agente.riesgo = riesgo
        accion, resolucion = resolver(defensores, negociar, anunciar)
        anunciar(dialogo[-1].paso + 1, "Seguridad", nombres[1:], "decisión", accion, resolucion)
        for agente in defensores:
            agente.comprometer(accion)
        movimiento, dano = adversario.avanzar(accion, azar)
        turnos.append(Turno(numero, fase, adversario.fase, avisos, previa, riesgo, accion,
                            movimiento, dano, COSTES[accion][1], resolucion, tuple(dialogo)))
        # La contención real permanece oculta. La creencia predice su probabilidad.
        previa = riesgo * (1 - DINAMICA[accion][0])
    return tuple(turnos)
