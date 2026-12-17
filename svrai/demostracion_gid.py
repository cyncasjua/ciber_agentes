"""Reproduce un incidente ficticio de gestión de identidades y registra su respuesta."""

from argparse import ArgumentParser
from dataclasses import asdict, dataclass
from enum import IntEnum
from pathlib import Path

from svrai.rutas import RESULTADOS, escribir
from svrai.simulacion_consenso import Intercambio, decidir_consenso
from svrai.configuracion import COSTES, MONITORIZAR, ORIGINAL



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
    contencion: float
    avance: float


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


CUENTA = "gid-demo-001"
CONFIGURACION = "B"
DESTINO = RESULTADOS / "gid" / "traza.csv"
EVIDENCIAS = (
    ("Seguridad", False, "La alerta general no detecta una señal concluyente."),
    ("Identidad", True, "El registro de identidad señala una sesión fuera del patrón habitual."),
    ("Disponibilidad", True, "El servicio detecta actividad atípica de una cuenta necesaria para operar."),
)
# Valores fijados para reproducir este caso ilustrativo.
AZAR_RESPUESTA = AzarTurno(contencion=0.20, avance=0.40)
AZAR_SEGUIMIENTO = AzarTurno(contencion=0.90, avance=0.40)

PERMISOS = {
    MONITORIZAR: frozenset({"consultar_cuenta", "modificar_permisos"}),
    "limitar": frozenset({"consultar_cuenta"}),
    "bloquear": frozenset(),
}


@dataclass(frozen=True)
class ComprobacionAcceso:
    etapa: str
    medida: str
    solicitud: str
    permitida: bool


@dataclass
class CuentaGID:
    medida: str = MONITORIZAR

    def autoriza(self, solicitud: str) -> bool:
        return solicitud in PERMISOS[self.medida]


def _comprobar_acceso(etapa: str, cuenta: CuentaGID, comprobaciones: list[ComprobacionAcceso]):
    for solicitud in ("consultar_cuenta", "modificar_permisos"):
        comprobaciones.append(ComprobacionAcceso(etapa, cuenta.medida, solicitud,
                                                 cuenta.autoriza(solicitud)))


def simular_gid(azar_respuesta: AzarTurno = AZAR_RESPUESTA, *, procesos: bool = False,
                intercambios: list[Intercambio] | None = None,
                comprobaciones: list[ComprobacionAcceso] | None = None) -> list[dict]:
    """Ejecuta la negociación y comprueba el estado en el turno siguiente."""
    traza = []

    def registrar(turno, emisor, tipo, justificacion, accion="", **detalle):
        traza.append({
            "cuenta": CUENTA, "orden": len(traza) + 1, "turno": turno,
            "ronda": "", "emisor": emisor, "tipo": tipo, "accion": accion,
            "justificacion": justificacion, "preferida": "", "coste": "",
            "coste_preferida": "", "sobrecoste": "", "tolerancia": "", **detalle,
        })

    entorno = AdversarioSimulado(Fase.PRESION)
    cuenta = CuentaGID()
    if comprobaciones is not None:
        _comprobar_acceso("antes de la medida", cuenta, comprobaciones)
    registrar(1, "Entorno", "incidente",
              "Se abre una alerta por posible compromiso de una cuenta de GID.")
    for emisor, _, evidencia in EVIDENCIAS:
        registrar(1, emisor, "evidencia", evidencia)

    avisos = tuple(aviso for _, aviso, _ in EVIDENCIAS)
    decision = decidir_consenso(avisos, CONFIGURACION, procesos=procesos,
                                 escenario=ORIGINAL, intercambios=intercambios)
    for mensaje in decision.registro:
        detalle = asdict(mensaje)
        del detalle["orden"]
        registrar(1, **detalle)

    accion = decision.accion
    cuenta.medida = accion
    _, impacto = COSTES[accion]
    registrar(1, "GID simulado", "aplicación",
              f"Se aplica la medida ({decision.estado}). Impacto operativo modelado: {impacto:.0%}.",
              accion)
    movimiento, dano = entorno.avanzar(accion, azar_respuesta)
    registrar(1, "Entorno", "resultado",
              f"Se confirma el compromiso inicial. Tras aplicar la medida: {movimiento}. "
              f"Daño modelado: {dano:.3f}.", accion)

    movimiento, dano = entorno.avanzar(accion, AZAR_SEGUIMIENTO)
    if comprobaciones is not None:
        _comprobar_acceso("turno de seguimiento", cuenta, comprobaciones)
    estado = "contención confirmada" if entorno.fase == Fase.CONTENIDA else "incidente activo"
    registrar(2, "Entorno", "verificación",
              f"Se mantiene la medida y se comprueba el estado: {estado}. "
              f"Actividad: {movimiento}. Daño modelado: {dano:.3f}.", accion)
    return traza


def ejecutar(destino: Path = DESTINO, *, procesos: bool = False) -> None:
    intercambios = []
    comprobaciones = []
    traza = simular_gid(procesos=procesos, intercambios=intercambios, comprobaciones=comprobaciones)
    destino.parent.mkdir(parents=True, exist_ok=True)
    escribir(destino, traza)
    escribir(destino.with_name("intercambios.csv"), map(asdict, intercambios))
    escribir(destino.with_name("accesos.csv"), map(asdict, comprobaciones))
    print(f"Demostración GID · {CUENTA} · política {CONFIGURACION}")
    for fila in traza:
        ronda = f" · R{fila['ronda']}" if fila["ronda"] != "" else ""
        accion = f" · {fila['accion']}" if fila["accion"] else ""
        print(f"{fila['orden']:02} · T{fila['turno']}{ronda} · "
              f"{fila['emisor']} · {fila['tipo']}{accion} · {fila['justificacion']}")
    print(f"Traza guardada en {destino}")
    print(f"Mensajes entre coordinador y defensores: {destino.with_name('intercambios.csv')}")
    print(f"Comprobaciones de permisos: {destino.with_name('accesos.csv')}")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--procesos", action="store_true",
                        help="Ejecutar cada defensor en su propio proceso local")
    ejecutar(procesos=parser.parse_args().procesos)
