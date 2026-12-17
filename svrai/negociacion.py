"""Mensajes y ejecución local o en procesos de los agentes defensores."""

from contextlib import contextmanager
from dataclasses import dataclass
from multiprocessing import get_context
from multiprocessing.connection import Connection
from os import getpid

from svrai.configuracion import Aviso, ORIGINAL, posterior
from svrai.agentes import Defensor, Disponibilidad, Identidad, Seguridad


@dataclass(frozen=True)
class PedirAviso:
    pass


@dataclass(frozen=True)
class Evidencias:
    otros_avisos: tuple[tuple[str, Aviso], ...]
    ponderar: bool


@dataclass(frozen=True)
class Propuesta:
    accion: str
    tratadas: frozenset[str]


Solicitud = PedirAviso | Evidencias | Propuesta


@dataclass(frozen=True)
class Informe:
    aviso: Aviso


@dataclass(frozen=True)
class Alegato:
    accion: str
    favorita: str
    texto: str
    coste: float
    coste_favorita: float
    tolerancia: float

    @property
    def sobrecoste(self) -> float:
        return self.coste - self.coste_favorita


@dataclass(frozen=True)
class Preferencia:
    riesgo: float
    alegato: Alegato


@dataclass(frozen=True)
class Voto:
    acepta: bool
    alegato: Alegato
    alternativa: Alegato | None


Respuesta = Informe | Preferencia | Voto
DEFENSORES = {"Seguridad": Seguridad, "Identidad": Identidad,
              "Disponibilidad": Disponibilidad}


class AgenteNegociador:
    """Conserva su observación, sus costes y su intención en su propio estado."""

    def __init__(self, defensor: Defensor, aviso: Aviso, tolerancia: float, escenario=ORIGINAL):
        self._defensor = defensor
        defensor.escenario = escenario
        self._defensor.aviso_privado = aviso
        self._tolerancia = tolerancia
        self._favorita: str | None = None

    def _alegato(self, accion: str, complemento: str = "") -> Alegato:
        favorita = self._favorita
        assert favorita is not None
        agente = self._defensor
        return Alegato(accion, favorita, agente.alegato(accion, favorita) + complemento,
                       agente.coste(accion), agente.coste(favorita), self._tolerancia)

    def recibir(self, solicitud: Solicitud) -> Respuesta:
        agente = self._defensor
        match solicitud:
            case PedirAviso():
                return Informe(agente.aviso_privado)
            case Evidencias(otros_avisos, ponderar):
                avisos = dict(otros_avisos)
                avisos[agente.nombre] = agente.aviso_privado
                agente.riesgo = posterior(tuple(avisos[nombre] for nombre in DEFENSORES), ponderar, agente.escenario)
                self._favorita = agente.propone()
                return Preferencia(agente.riesgo, self._alegato(self._favorita))
            case Propuesta(accion, tratadas):
                assert self._favorita is not None
                acepta, exceso = agente.votar(accion, self._favorita, self._tolerancia)
                voto = self._alegato(
                    accion, f" Sobrecoste {exceso:.3f}, tolerancia {self._tolerancia:.3f}."
                )
                alternativa = None if acepta else agente.contraproponer(accion, tratadas)
                return Voto(acepta, voto, self._alegato(alternativa) if alternativa else None)
        raise TypeError(f"Mensaje desconocido: {solicitud!r}")


def _buzon(conexion: Connection, nombre: str, aviso: Aviso, tolerancia: float, escenario) -> None:
    agente = AgenteNegociador(DEFENSORES[nombre](), aviso, tolerancia, escenario)
    with conexion:
        while True:
            solicitud = conexion.recv()
            if solicitud is None:
                return
            conexion.send(agente.recibir(solicitud))


@contextmanager
def canal_defensores(observaciones: dict[str, Aviso], tolerancias: dict[str, float],
                    procesos: bool, escenario=ORIGINAL):
    """Entrega el mismo mensaje en memoria o por una tubería local."""
    if not procesos:
        actores = {nombre: AgenteNegociador(DEFENSORES[nombre](), aviso, tolerancias[nombre], escenario)
                   for nombre, aviso in observaciones.items()}

        def enviar(nombre: str, solicitud: Solicitud) -> tuple[Respuesta, int | None]:
            return actores[nombre].recibir(solicitud), getpid()

        yield enviar
        return

    contexto = get_context("spawn")
    buzones = {}
    try:
        for nombre, aviso in observaciones.items():
            coordinador, defensor = contexto.Pipe()
            proceso = contexto.Process(target=_buzon,
                                       args=(defensor, nombre, aviso, tolerancias[nombre], escenario))
            with defensor:
                try:
                    proceso.start()
                except BaseException:
                    coordinador.close()
                    proceso.close()
                    raise
            buzones[nombre] = coordinador, proceso

        def enviar(nombre: str, solicitud: Solicitud) -> tuple[Respuesta, int | None]:
            conexion, proceso = buzones[nombre]
            conexion.send(solicitud)
            if not conexion.poll(5):
                raise TimeoutError(f"{nombre} no respondió a {type(solicitud).__name__}")
            return conexion.recv(), proceso.pid

        yield enviar
    finally:
        for conexion, proceso in buzones.values():
            with conexion:
                if proceso.is_alive():
                    try:
                        conexion.send(None)
                    except (OSError, EOFError):
                        pass
        for _, proceso in buzones.values():
            proceso.join(timeout=1)
            if proceso.is_alive():
                proceso.terminate()
                proceso.join()
            proceso.close()
