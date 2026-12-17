"""Decisiones individuales y colectivas ante incidentes sintéticos."""

from dataclasses import dataclass
from random import Random

from svrai.negociacion import (
    DEFENSORES, Alegato, Evidencias, Informe, PedirAviso, Preferencia,
    Propuesta, Solicitud, Voto, canal_defensores,
)
from svrai.configuracion import (
    ORIGINAL, Escenario, SEMILLA,
    COSTES, MONITORIZAR, NUM_CUENTAS, PREVALENCIA, PROB_AUSENCIA,
    ROLES, Aviso, Avisos,
)


# Mismo orden de mecanismos en las dos condiciones de fiabilidad.
MECANISMOS = (*DEFENSORES, "Unanimidad", "Mayoría", "Aprobación")
GRUPOS = {"Común": "AEGBIK", "Específica": "CFHDJL"}
CONFIGURACIONES = {
    codigo: (mecanismo, fuente == "Específica")
    for fuente, codigos in GRUPOS.items()
    for codigo, mecanismo in zip(codigos, MECANISMOS, strict=True)
}
UMBRALES = {"Unanimidad": 3, "Mayoría": 2, "Aprobación": 2}


PROB_EXITO = 0.60
PROB_INTENTO = PREVALENCIA / PROB_EXITO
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
    intercambios: int
    apoyos: int | None = None

    @property
    def envios(self):
        return 2 * self.intercambios



@dataclass(frozen=True)
class Intercambio:
    orden: int
    ronda: int
    defensor: str
    pid_defensor: int | None
    mensaje: str
    accion: str
    respuesta: str
    accion_respuesta: str
    aviso: Aviso
    riesgo_defensor: float | None
    acepta: bool | None
    contrapropuesta: str


def crear_lote(n: int = NUM_CUENTAS, semilla: int = SEMILLA) -> list[Caso]:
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


def decidir_consenso(avisos: Avisos, configuracion: str, *, procesos: bool = False,
                     escenario: Escenario = ORIGINAL,
                     intercambios: list[Intercambio] | None = None) -> Resolucion:
    """La deliberación usa solo los informes. La verdad se revela fuera de aquí."""
    observaciones = dict(zip(DEFENSORES, avisos, strict=True))
    tolerancias = {rol: t * escenario.tolerancia for rol, t in TOLERANCIAS.items()}
    with canal_defensores(observaciones, tolerancias, procesos, escenario) as enviar:
        return _coordinar(configuracion, enviar, intercambios, escenario)


def elegir_aprobacion(recuento: dict[str, tuple[int, float]], escenario=ORIGINAL) -> str | None:
    """Prioriza votos, menor suma de costes y menor impacto de servicio."""
    candidatas = (a for a, (n, _) in recuento.items() if n >= UMBRALES["Aprobación"])
    return min(candidatas, default=None,
               key=lambda a: (-recuento[a][0], recuento[a][1], escenario.efectos(a)[1], a))


def _coordinar(configuracion, enviar, intercambios, escenario):
    mecanismo, ponderar = CONFIGURACIONES[configuracion]
    negociar = mecanismo in UMBRALES
    iniciador = escenario.inicia if negociar else mecanismo
    registro = []
    consultas = 0

    def consultar(ronda: int, defensor: str, solicitud: Solicitud):
        nonlocal consultas
        consultas += 1
        respuesta, pid = enviar(defensor, solicitud)
        if intercambios is not None:
            alegato = respuesta.alegato if isinstance(respuesta, (Preferencia, Voto)) else None
            alternativa = respuesta.alternativa if isinstance(respuesta, Voto) else None
            intercambios.append(Intercambio(
                len(intercambios) + 1, ronda, defensor, pid, type(solicitud).__name__,
                getattr(solicitud, "accion", ""), type(respuesta).__name__,
                alegato.accion if alegato is not None else "",
                respuesta.aviso if isinstance(respuesta, Informe) else None,
                respuesta.riesgo if isinstance(respuesta, Preferencia) else None,
                respuesta.acepta if isinstance(respuesta, Voto) else None,
                alternativa.accion if alternativa is not None else "",
            ))
        return respuesta

    def registrar(ronda, emisor, tipo, accion, justificacion, preferida="",
                  coste=None, coste_preferida=None, sobrecoste=None, tolerancia=None):
        registro.append(MensajeConsenso(len(registro) + 1, ronda, emisor, tipo, accion,
                                        justificacion, preferida, coste, coste_preferida,
                                        sobrecoste, tolerancia))

    informes = {}
    for nombre in DEFENSORES:
        informe = consultar(0, nombre, PedirAviso())
        assert isinstance(informe, Informe)
        informes[nombre] = informe.aviso
        etiqueta = {True: "positivo", False: "negativo", None: "ausente"}[informe.aviso]
        registrar(0, nombre, "aviso", "", f"Informe {etiqueta}.")
    participantes = DEFENSORES if negociar else (iniciador,)
    preferencias = {}
    for nombre in participantes:
        otros = tuple((emisor, aviso) for emisor, aviso in informes.items() if emisor != nombre)
        preferencia = consultar(0, nombre, Evidencias(otros, ponderar))
        assert isinstance(preferencia, Preferencia)
        preferencias[nombre] = preferencia

    inicial = preferencias[iniciador]
    riesgo = inicial.riesgo
    registrar(0, "Coordinador", "estimación", "", f"Riesgo estimado: {riesgo:.2%}.")

    def publicar(ronda: int, nombre: str, tipo: str, alegato: Alegato, complemento: str = ""):
        registrar(ronda, nombre, tipo, alegato.accion, alegato.texto + complemento, alegato.favorita,
                  alegato.coste, alegato.coste_favorita, alegato.sobrecoste, alegato.tolerancia)

    if not negociar:
        publicar(0, iniciador, "decisión directa", inicial.alegato)
        return Resolucion(riesgo, inicial.alegato.accion, "decisión directa", 0, tuple(registro), consultas)

    for nombre, preferencia in preferencias.items():
        publicar(0, nombre, "preferencia inicial", preferencia.alegato)

    if mecanismo == "Aprobación":
        recuento = {}
        # La agenda completa ya está fijada. No se piden alternativas.
        agenda = frozenset(COSTES)
        for ronda, accion in enumerate(COSTES, 1):
            registrar(ronda, "Coordinador", "propuesta", accion, f"Se vota {accion}.")
            votos = []
            for nombre in DEFENSORES:
                voto = consultar(ronda, nombre, Propuesta(accion, agenda))
                assert isinstance(voto, Voto)
                publicar(ronda, nombre, "acepta" if voto.acepta else "objeta", voto.alegato)
                votos.append(voto)
            recuento[accion] = (sum(v.acepta for v in votos),
                                sum(v.alegato.coste for v in votos))
        ganadora = elegir_aprobacion(recuento, escenario)
        detalle = " · ".join(f"{a} {n}/3 (coste total {c:.4f})"
                             for a, (n, c) in recuento.items())
        estado = "consenso" if ganadora else "sin consenso"
        motivo = (f"Se elige {ganadora} por apoyos, coste total y, si hay empate, impacto."
                  if ganadora else "Ninguna medida alcanza dos votos. Se aplica el respaldo.")
        registrar(len(agenda), "Coordinador", estado, ganadora or RESPALDO,
                  f"{detalle}. {motivo}")
        return Resolucion(riesgo, ganadora or RESPALDO, estado, len(agenda), tuple(registro),
                          consultas, recuento[ganadora][0] if ganadora else None)

    pendientes = [(iniciador, inicial.alegato)]
    primera_mayoria = None
    tratadas = set()
    for ronda in range(1, LIMITE_RONDAS + 1):
        if not pendientes:
            break
        autor, alegato = pendientes.pop(0)
        propuesta = alegato.accion
        tratadas.add(propuesta)
        publicar(ronda, autor, "propuesta", alegato)
        votos = {}
        mensaje = Propuesta(propuesta, frozenset(tratadas))
        for nombre in DEFENSORES:
            voto = consultar(ronda, nombre, mensaje)
            assert isinstance(voto, Voto)
            publicar(ronda, nombre, "acepta" if voto.acepta else "objeta", voto.alegato)
            votos[nombre] = voto
        apoyos = sum(voto.acepta for voto in votos.values())
        if apoyos >= 2 and primera_mayoria is None:
            primera_mayoria = propuesta
        if apoyos >= UMBRALES[mecanismo]:
            registrar(ronda, "Coordinador", "consenso", propuesta,
                      f"{mecanismo}. Votos a favor {apoyos} de 3.")
            return Resolucion(riesgo, propuesta, "consenso", ronda, tuple(registro), consultas, apoyos)
        for nombre in PRIORIDAD_ALTERNATIVAS:
            voto = votos[nombre]
            alternativa = voto.alternativa
            if alternativa is not None:
                publicar(ronda, nombre, "contrapropuesta", alternativa,
                         f" Alternativa a {propuesta} (coste {voto.alegato.coste:.3f}).")
                if all(a.accion != alternativa.accion for _, a in pendientes):
                    pendientes.append((nombre, alternativa))

    motivo = ("Se alcanzó el límite de rondas." if len(tratadas) == LIMITE_RONDAS
              else "Se agotaron las alternativas pendientes.")
    respaldo = RESPALDO
    if mecanismo == "Unanimidad":
        if escenario.respaldo == "mayoría":
            respaldo = primera_mayoria or MONITORIZAR
        elif escenario.respaldo == "riesgo":
            # Menor pérdida esperada con pesos sociales iguales, sin conocer el estado real.
            def perdida(accion):
                r, d = escenario.efectos(accion)
                return riesgo * r + d
            respaldo = min(COSTES, key=perdida)
        else:
            respaldo = escenario.respaldo
    registrar(len(tratadas), "Coordinador", "sin consenso", respaldo,
              f"Sin acuerdo por {mecanismo.lower()}. {motivo} Se aplica {respaldo} como respaldo.")
    return Resolucion(riesgo, respaldo, "sin consenso", len(tratadas), tuple(registro), consultas)
