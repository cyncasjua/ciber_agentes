"""Reproduce un incidente ficticio de gestión de identidades y registra su respuesta."""

import csv
from dataclasses import asdict
from pathlib import Path

from svrai.rutas import RESULTADOS
from svrai.simulacion_consenso import decidir_consenso
from svrai.simulacion_piloto import COSTES
from svrai.simulacion_temporal import AdversarioSimulado, AzarTurno, Fase


CUENTA = "gid-demo-001"
CONFIGURACION = "B"
DESTINO = RESULTADOS / "gid" / "traza.csv"
EVIDENCIAS = (
    ("Seguridad", False, "La alerta general no detecta una señal concluyente."),
    ("Identidad", True, "El registro de identidad señala una sesión fuera del patrón habitual."),
    ("Disponibilidad", True, "El servicio detecta actividad atípica de una cuenta necesaria para operar."),
)
# Valores fijados para reproducir este caso ilustrativo.
AZAR_RESPUESTA = AzarTurno((), contencion=0.20, avance=0.40)
AZAR_SEGUIMIENTO = AzarTurno((), contencion=0.90, avance=0.40)


def simular_gid(azar_respuesta: AzarTurno = AZAR_RESPUESTA) -> list[dict]:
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
    registrar(1, "Entorno", "incidente",
              "Se abre una alerta por posible compromiso de una cuenta de GID.")
    for emisor, _, evidencia in EVIDENCIAS:
        registrar(1, emisor, "evidencia", evidencia)

    avisos = tuple(aviso for _, aviso, _ in EVIDENCIAS)
    decision = decidir_consenso(avisos, CONFIGURACION)
    for mensaje in decision.registro:
        detalle = asdict(mensaje)
        del detalle["orden"]
        registrar(1, **detalle)

    accion = decision.accion
    _, impacto = COSTES[accion]
    registrar(1, "GID simulado", "aplicación",
              f"Se aplica la medida ({decision.estado}). Impacto operativo modelado: {impacto:.0%}.",
              accion)
    movimiento, dano = entorno.avanzar(accion, azar_respuesta)
    registrar(1, "Entorno", "resultado",
              f"Se confirma el compromiso inicial. Tras aplicar la medida: {movimiento}. "
              f"Daño modelado: {dano:.3f}.", accion)

    movimiento, dano = entorno.avanzar(accion, AZAR_SEGUIMIENTO)
    estado = "contención confirmada" if entorno.fase == Fase.CONTENIDA else "incidente activo"
    registrar(2, "Entorno", "verificación",
              f"Se mantiene la medida y se comprueba el estado: {estado}. "
              f"Actividad: {movimiento}. Daño modelado: {dano:.3f}.", accion)
    return traza


def ejecutar(destino: Path = DESTINO) -> None:
    traza = simular_gid()
    destino.parent.mkdir(parents=True, exist_ok=True)
    with destino.open("w", encoding="utf-8-sig", newline="") as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=traza[0].keys())
        escritor.writeheader()
        escritor.writerows(traza)
    print(f"Demostración GID · {CUENTA} · política {CONFIGURACION}")
    for fila in traza:
        ronda = f" · R{fila['ronda']}" if fila["ronda"] != "" else ""
        accion = f" · {fila['accion']}" if fila["accion"] else ""
        print(f"{fila['orden']:02} · T{fila['turno']}{ronda} · "
              f"{fila['emisor']} · {fila['tipo']}{accion} · {fila['justificacion']}")
    print(f"Traza guardada en {destino}")


if __name__ == "__main__":
    ejecutar()
