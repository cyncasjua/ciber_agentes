"""Compara cuatro políticas sobre el mismo lote y exporta el registro íntegro."""

import csv
from collections import Counter
from dataclasses import asdict
from functools import lru_cache
from math import sqrt
from statistics import mean, stdev

from svrai.experimento_piloto import CONTRASTES, figura_resultados
from svrai.rutas import RESULTADOS
from svrai.simulacion_piloto import (
    CONFIGURACIONES, COSTES, MONITORIZAR, PREVALENCIA, Incidente,
    etiqueta, masa_incidente, patrones,
)
from svrai.simulacion_consenso import (
    PROB_INTENTO, Caso, EventoAtacante, MensajeConsenso, coste_real, crear_lote,
    decidir_consenso,
)


DESTINO = RESULTADOS / "consenso"
ESTRATOS = {
    "Todos": lambda caso: True,
    "Informes completos": lambda caso: None not in caso.avisos,
    "Algún informe ausente": lambda caso: None in caso.avisos,
    "Informes contradictorios": lambda caso: True in caso.avisos and False in caso.avisos,
    "Disponibilidad se equivoca": lambda caso: (
        caso.avisos[2] is not None and caso.avisos[2] != caso.evento.comprometida
    ),
    "Disponibilidad acierta": lambda caso: caso.avisos[2] == caso.evento.comprometida,
    "Intento sin compromiso": lambda caso: (
        caso.evento.accion == "intento simulado" and not caso.evento.comprometida
    ),
    "Alerta sin intento": lambda caso: caso.evento.accion == "sin intento",
}


@lru_cache(maxsize=None)
def resolver(avisos, cfg):
    return decidir_consenso(avisos, cfg)


def registro_caso(caso, cfg):
    resolucion = resolver(caso.avisos, cfg)
    entrada = MensajeConsenso(0, 0, "Atacante", "evento", caso.evento.accion,
                              f"Cuenta ficticia {caso.cuenta}.")
    estado = "comprometida" if caso.evento.comprometida else "legítima"
    revelacion = MensajeConsenso(len(resolucion.registro) + 1, resolucion.rondas,
                                 "Entorno", "revelación", "",
                                 f"Estado real para evaluación: {estado}.")
    return (entrada, *resolucion.registro, revelacion)


def contrafactuales(caso, cfg):
    d = resolver(caso.avisos, cfg)
    preferidas = {m.accion for m in d.registro if m.tipo == "preferencia inicial"}
    propuestas = {m.accion for m in d.registro if m.tipo in ("propuesta", "contrapropuesta")}
    return [
        {"accion": accion, "preferida_inicial": accion in preferidas,
         "propuesta": accion in propuestas, "aplicada": accion == d.accion,
         "residual_real": residual, "impacto": impacto, "perdida_real": perdida,
         "perdida_esperada": (d.riesgo * COSTES[accion][0] + impacto) / 2}
        for accion in COSTES
        for residual, impacto, perdida in (coste_real(accion, caso.evento.comprometida),)
    ]


def poblacion_exacta():
    casos = []
    sin_intento = (1 - PROB_INTENTO) / (1 - PREVALENCIA)
    for avisos in patrones():
        for comprometida in (False, True):
            masa = masa_incidente(Incidente(comprometida, avisos))
            if comprometida:
                casos.append((Caso(0, "", EventoAtacante("intento simulado", True), avisos), masa))
            else:
                casos.extend([
                    (Caso(0, "", EventoAtacante("sin intento", False), avisos), masa * sin_intento),
                    (Caso(0, "", EventoAtacante("intento simulado", False), avisos),
                     masa * (1 - sin_intento)),
                ])
    return casos


def resumir(casos, cfg):
    total = sum(peso for _, peso in casos)
    a = Counter()
    for caso, peso in casos:
        d = resolver(caso.avisos, cfg)
        comprometida = caso.evento.comprometida
        residual, impacto, perdida = coste_real(d.accion, comprometida)
        a["perdida"] += peso * perdida
        a["impacto"] += peso * impacto
        a["residual"] += peso * residual
        a["brier"] += peso * (d.riesgo - comprometida) ** 2
        a["intervencion"] += peso * (not comprometida and d.accion != MONITORIZAR)
        a["comprometidas"] += peso * comprometida
        a["legitimas"] += peso * (not comprometida)
        a["consenso"] += peso * (d.estado == "consenso")
        a["respaldo"] += peso * (d.estado == "sin consenso")
        a["rondas"] += peso * d.rondas
        a["rondas_consenso"] += peso * d.rondas * (d.estado == "consenso")
        a["mensajes"] += peso * len(d.registro)
        a[d.accion] += peso
        for tipo in ("objeta", "contrapropuesta"):
            a[tipo] += peso * sum(m.tipo == tipo for m in d.registro)
    tasas = {k: a[k] / total for k in (
        "perdida", "impacto", "brier", "consenso", "respaldo", "rondas", "mensajes",
        "objeta", "contrapropuesta", *COSTES,
    )}
    tasas.update({
        "residual": a["residual"] / a["comprometidas"] if a["comprometidas"] else None,
        "intervencion_legitimas": a["intervencion"] / a["legitimas"] if a["legitimas"] else None,
        "rondas_hasta_consenso": a["rondas_consenso"] / a["consenso"] if a["consenso"] else None,
    })
    return tasas


def escoger(lote):
    con_acuerdo = [
        (caso, cfg) for caso in lote for cfg in ("B", "D")
        if resolver(caso.avisos, cfg).estado == "consenso" and resolver(caso.avisos, cfg).rondas > 1
    ]
    return max(con_acuerdo, key=lambda par: (
        not par[0].evento.comprometida, par[0].evento.accion == "intento simulado",
        len({m.accion for m in resolver(par[0].avisos, par[1]).registro
             if m.tipo == "preferencia inicial"}), -par[0].numero,
    ))


def ejecutar():
    lote = crear_lote()
    muestra = [(caso, 1) for caso in lote]
    exacto = poblacion_exacta()
    resumen = [
        {"config": cfg, "origen": origen, **resumir(casos, cfg)}
        for origen, casos in (("Muestra", muestra), ("Exacto", exacto)) for cfg in CONFIGURACIONES
    ]
    poblacion = {f["config"]: f for f in resumen if f["origen"] == "Exacto"}
    contrastes = []
    for primera, segunda, descripcion in CONTRASTES:
        diferencias = [
            coste_real(resolver(c.avisos, primera).accion, c.evento.comprometida)[2]
            - coste_real(resolver(c.avisos, segunda).accion, c.evento.comprometida)[2]
            for c in lote
        ]
        delta = mean(diferencias)
        margen = 1.96 * stdev(diferencias) / sqrt(len(diferencias))
        contrastes.append({
            "contraste": f"{primera} − {segunda}", "descripcion": descripcion,
            "delta": delta, "ic_inf": delta - margen, "ic_sup": delta + margen,
            "delta_exacto": poblacion[primera]["perdida"] - poblacion[segunda]["perdida"],
        })
    estratos = []
    for nombre, incluir in ESTRATOS.items():
        casos = [(c, peso) for c, peso in exacto if incluir(c)]
        n = sum(incluir(c) for c in lote)
        for cfg in CONFIGURACIONES:
            estratos.append({"estrato": nombre, "config": cfg, "n_muestra": n,
                             "masa": sum(peso for _, peso in casos), **resumir(casos, cfg)})
    return lote, resumen, contrastes, estratos, escoger(lote)


def ficha(caso):
    return {
        "incidente": caso.numero, "cuenta": caso.cuenta, "evento": caso.evento.accion,
        "comprometida": int(caso.evento.comprometida), "avisos": etiqueta(caso.avisos),
    }


def fila_decision(caso, cfg):
    d = resolver(caso.avisos, cfg)
    residual, impacto, perdida = coste_real(d.accion, caso.evento.comprometida)
    return {
        "incidente": caso.numero, "config": cfg, "riesgo_estimado": d.riesgo,
        "accion": d.accion, "resultado": d.estado, "rondas": d.rondas,
        "mensajes": len(d.registro), "residual_real": residual, "impacto": impacto,
        "perdida": perdida,
    }


def escribir(ruta, filas, encabezados=None):
    filas = iter(filas)
    primera = next(filas)
    with ruta.open("w", encoding="utf-8-sig", newline="") as salida:
        escritor = csv.DictWriter(salida, fieldnames=encabezados or primera.keys())
        escritor.writeheader()
        escritor.writerow(primera)
        escritor.writerows(filas)


def exportar(lote, resumen, contrastes, estratos, ejemplo, destino=DESTINO):
    destino.mkdir(parents=True, exist_ok=True)
    caso, cfg = ejemplo
    escribir(destino / "eventos.csv", (ficha(c) for c in lote))
    escribir(destino / "decisiones.csv",
             (fila_decision(c, k) for c in lote for k in CONFIGURACIONES))
    escribir(destino / "intervenciones.csv",
             ({"incidente": c.numero, "config": k, **asdict(m)}
              for c in lote for k in CONFIGURACIONES for m in resolver(c.avisos, k).registro))
    escribir(destino / "transcripcion.csv", (asdict(m) for m in registro_caso(caso, cfg)))
    escribir(destino / "contrafactuales.csv", contrafactuales(caso, cfg))
    for nombre, filas in (("metricas", resumen), ("contrastes", contrastes), ("estratos", estratos)):
        escribir(destino / f"{nombre}.csv", filas)


def graficar(resumen, contrastes, destino=DESTINO):
    fig = figura_resultados(resumen, contrastes)
    fig.savefig(destino / "resultados.png", dpi=180)
    fig.savefig(destino / "resultados.pdf")
    return fig


def mostrar(caso, cfg):
    d = resolver(caso.avisos, cfg)
    print(f"Incidente {caso.numero} · {cfg} · avisos {etiqueta(caso.avisos)}")
    for m in registro_caso(caso, cfg):
        print(f"{m.orden:02} · R{m.ronda} · {m.emisor} · {m.tipo} · "
              f"{m.accion or '—'} · {m.justificacion}")
    print(f"Medida aplicada: {d.accion} ({d.estado}).")


if __name__ == "__main__":
    from argparse import ArgumentParser

    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--incidente", type=int, help="Identificador del incidente que se quiere leer")
    parser.add_argument("--config", choices=CONFIGURACIONES, default="B")
    opciones = parser.parse_args()
    if opciones.incidente is None:
        import matplotlib

        matplotlib.use("Agg")
        from matplotlib import pyplot as plt

        datos = ejecutar()
        exportar(*datos)
        plt.close(graficar(datos[1], datos[2]))
    else:
        lote = crear_lote()
        if not 1 <= opciones.incidente <= len(lote):
            parser.error(f"--incidente debe estar entre 1 y {len(lote)}")
        mostrar(lote[opciones.incidente - 1], opciones.config)
