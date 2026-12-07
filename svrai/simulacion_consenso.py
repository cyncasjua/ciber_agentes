"""Incidentes sintéticos y negociación unánime entre tres defensores."""

from dataclasses import dataclass
from random import Random

from svrai.simulacion_piloto import (
    CONFIGURACIONES, COSTES, MONITORIZAR, NUM_CUENTAS, PREVALENCIA, PROB_AUSENCIA,
    ROLES, Avisos, combinar_avisos,
)
from svrai.simulacion_temporal import Disponibilidad, Identidad, Seguridad


PROB_EXITO = 0.60
PROB_INTENTO = PREVALENCIA / PROB_EXITO
SEMILLA_CONSENSO = 2026
RESPALDO = MONITORIZAR
LIMITE_RONDAS = len(COSTES)
# Sacrificio máximo de utilidad que cada rol está dispuesto a aceptar.
TOLERANCIAS = {"Seguridad": 0.060, "Identidad": 0.040, "Disponibilidad": 0.050}
PRIORIDAD_ALTERNATIVAS = ("Identidad", "Disponibilidad", "Seguridad")


@dataclass(frozen=True)
class EventoAtacante:
    accion: str
    comprometida: bool


class Atacante:
    """Con el objetivo de comprometer una cuenta ficticia, puede emitir un intento."""

    def actuar(self, rng: Random) -> str:
        return "intento simulado" if rng.random() < PROB_INTENTO else "sin intento"


def resolver_evento(accion: str, rng: Random) -> EventoAtacante:
    exito = rng.random() < PROB_EXITO
    return EventoAtacante(accion, accion == "intento simulado" and exito)


@dataclass(frozen=True)
class Caso:
    numero: int
    cuenta: str
    evento: EventoAtacante
    avisos: Avisos


@dataclass(frozen=True)
class MensajeConsenso:
    orden: int
    ronda: int
    emisor: str
    tipo: str
    accion: str
    justificacion: str
    preferida: str = ""
    coste: float | None = None
    coste_preferida: float | None = None
    sobrecoste: float | None = None
    tolerancia: float | None = None


@dataclass(frozen=True)
class Resolucion:
    riesgo: float
    accion: str
    estado: str
    rondas: int
    registro: tuple[MensajeConsenso, ...]


def crear_lote(n: int = NUM_CUENTAS, semilla: int = SEMILLA_CONSENSO) -> list[Caso]:
    rng = Random(semilla)
    atacante = Atacante()
    lote = []
    for numero in range(1, n + 1):
        evento = resolver_evento(atacante.actuar(rng), rng)
        avisos = []
        for _, precision in ROLES.values():
            acierto = rng.random() < precision
            ausente = rng.random() < PROB_AUSENCIA
            avisos.append(None if ausente else evento.comprometida == acierto)
        lote.append(Caso(numero, f"cuenta-{numero:04}", evento, tuple(avisos)))
    return lote


def decidir_consenso(avisos: Avisos, configuracion: str) -> Resolucion:
    """La deliberación usa solo los informes. La verdad se revela fuera de aquí."""
    negociar, ponderar = CONFIGURACIONES[configuracion]
    riesgo = combinar_avisos(avisos, ponderar)
    defensores = {a.nombre: a for a in (Seguridad(), Identidad(), Disponibilidad())}
    favoritas = {}
    registro = []

    def registrar(ronda, emisor, tipo, accion, justificacion, preferida="",
                  coste=None, coste_preferida=None, sobrecoste=None, tolerancia=None):
        registro.append(MensajeConsenso(len(registro) + 1, ronda, emisor, tipo, accion,
                                        justificacion, preferida, coste, coste_preferida,
                                        sobrecoste, tolerancia))

    for agente, aviso in zip(defensores.values(), avisos, strict=True):
        agente.aviso_privado = aviso
        agente.riesgo = riesgo
        favoritas[agente.nombre] = agente.propone()
        informe = {True: "positivo", False: "negativo", None: "ausente"}[aviso]
        registrar(0, agente.nombre, "aviso", "", f"Informe {informe}.")
    registrar(0, "Coordinador", "estimación", "", f"Riesgo estimado: {riesgo:.2%}.")
    seguridad = defensores["Seguridad"]
    inicial = favoritas[seguridad.nombre]

    def publicar(ronda, agente, tipo, accion, justificacion=None):
        favorita = favoritas[agente.nombre]
        coste = agente.coste(accion)
        base = agente.coste(favorita)
        registrar(ronda, agente.nombre, tipo, accion,
                  justificacion or agente.alegato(accion, favorita), favorita,
                  coste, base, coste - base, TOLERANCIAS[agente.nombre])

    if not negociar:
        publicar(0, seguridad, "decisión directa", inicial)
        return Resolucion(riesgo, inicial, "decisión directa", 0, tuple(registro))

    for agente in defensores.values():
        publicar(0, agente, "preferencia inicial", favoritas[agente.nombre])

    pendientes = [(seguridad.nombre, inicial)]
    tratadas = set()
    for ronda in range(1, LIMITE_RONDAS + 1):
        if not pendientes:
            break
        autor, propuesta = pendientes.pop(0)
        tratadas.add(propuesta)
        publicar(ronda, defensores[autor], "propuesta", propuesta)
        disidentes = []
        for nombre, agente in defensores.items():
            favorita = favoritas[nombre]
            tolerancia = TOLERANCIAS[nombre]
            acepta, exceso = agente.votar(propuesta, favorita, tolerancia)
            publicar(ronda, agente, "acepta" if acepta else "objeta", propuesta,
                     f"{agente.alegato(propuesta, favorita)} Sobrecoste {exceso:.3f}, "
                     f"tolerancia {tolerancia:.3f}.")
            if not acepta:
                disidentes.append(nombre)
        if not disidentes:
            registrar(ronda, "Coordinador", "consenso", propuesta,
                      "Seguridad, Identidad y Disponibilidad aceptaron la misma medida.")
            return Resolucion(riesgo, propuesta, "consenso", ronda, tuple(registro))
        for nombre in PRIORIDAD_ALTERNATIVAS:
            if nombre not in disidentes or ronda == LIMITE_RONDAS:
                continue
            agente = defensores[nombre]
            alternativa = agente.contraproponer(propuesta, tratadas)
            if alternativa is not None:
                publicar(ronda, agente, "contrapropuesta", alternativa,
                         f"{agente.alegato(alternativa, favoritas[nombre])} Alternativa a "
                         f"{propuesta} (coste {agente.coste(propuesta):.3f}).")
                if all(a != alternativa for _, a in pendientes):
                    pendientes.append((nombre, alternativa))

    motivo = ("Se alcanzó el límite de rondas." if len(tratadas) == LIMITE_RONDAS
              else "Se agotaron las alternativas pendientes.")
    registrar(len(tratadas), "Coordinador", "sin consenso", RESPALDO,
              f"Sin unanimidad. {motivo} Se aplica monitorizar como respaldo predefinido.")
    return Resolucion(riesgo, RESPALDO, "sin consenso", len(tratadas), tuple(registro))


def coste_real(accion: str, comprometida: bool) -> tuple[float, float, float]:
    residual, impacto = COSTES[accion]
    riesgo_efectivo = residual * comprometida
    return riesgo_efectivo, impacto, (riesgo_efectivo + impacto) / 2
