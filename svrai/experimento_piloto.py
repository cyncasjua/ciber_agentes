"""Evaluación emparejada y exportación de los resultados del experimento."""

import csv
from collections import Counter
from functools import lru_cache
from math import sqrt
from pathlib import Path
from statistics import mean, stdev

from svrai.rutas import RESULTADOS
from svrai.simulacion_piloto import (
    CONFIGURACIONES, COSTES, MONITORIZAR, Avisos, Decision, Incidente,
    decidir, etiqueta, generar_lote, masa_incidente, patrones,
)


CONTRASTES = (
    ("B", "A", "Negociación · fiabilidad común"),
    ("D", "C", "Negociación · fiabilidad específica"),
    ("C", "A", "Confianza · decisión directa"),
    ("D", "B", "Confianza · negociación"),
)

ESTRATOS = {
    "Todos": lambda i: True,
    "Informes completos": lambda i: None not in i.avisos,
    "Algún informe ausente": lambda i: None in i.avisos,
    "Avisos contradictorios": lambda i: True in i.avisos and False in i.avisos,
    "Disponibilidad se equivoca": lambda i: (
        i.avisos[2] is not None and i.avisos[2] != i.comprometida
    ),
    "Disponibilidad acierta": lambda i: i.avisos[2] == i.comprometida,
}


@lru_cache(maxsize=None)
def decision(avisos: Avisos, configuracion: str) -> Decision:
    return decidir(avisos, *CONFIGURACIONES[configuracion])


def perdida(incidente: Incidente, accion: str) -> float:
    residual, impacto = COSTES[accion]
    return (residual * incidente.comprometida + impacto) / 2


def resumir(casos: dict[Incidente, float], configuracion: str) -> dict[str, float]:
    total = sum(casos.values())
    acumulado = Counter()
    for incidente, peso in casos.items():
        d = decision(incidente.avisos, configuracion)
        residual, impacto = COSTES[d.accion]
        acumulado["perdida"] += peso * perdida(incidente, d.accion)
        acumulado["impacto"] += peso * impacto
        acumulado["brier"] += peso * (d.riesgo - incidente.comprometida) ** 2
        acumulado["mensajes"] += peso * len(d.traza)
        acumulado["pasos"] += peso * d.pasos
        acumulado["rondas"] += peso * d.rondas
        acumulado[d.accion] += peso
        acumulado["contrapropuestas_confirmadas"] += peso * (
            d.resolucion == "contrapropuesta confirmada"
        )
        if incidente.comprometida:
            acumulado["comprometidas"] += peso
            acumulado["residual"] += peso * residual
        else:
            acumulado["legitimas"] += peso
            acumulado["intervencion_legitimas"] += peso * (d.accion != MONITORIZAR)
    metricas = {
        clave: acumulado[clave] / total
        for clave in ("perdida", "impacto", "brier", "mensajes", "pasos", "rondas",
                      *COSTES, "contrapropuestas_confirmadas")
    }
    for clave, denominador in (("residual", "comprometidas"),
                               ("intervencion_legitimas", "legitimas")):
        metricas[clave] = (acumulado[clave] / acumulado[denominador]
                           if acumulado[denominador] else float("nan"))
    return metricas


def ejecutar() -> tuple[list, list, list, list]:
    lote = generar_lote()
    muestra = Counter(lote)
    poblacion = {
        incidente: masa_incidente(incidente)
        for avisos in patrones()
        for estado in (False, True)
        for incidente in (Incidente(estado, avisos),)
    }
    resumen = [
        {"config": cfg, "origen": origen, **resumir(casos, cfg)}
        for origen, casos in (("Muestra", muestra), ("Exacto", poblacion))
        for cfg in CONFIGURACIONES
    ]
    exactos = {fila["config"]: fila for fila in resumen if fila["origen"] == "Exacto"}
    contrastes = []
    for izquierda, derecha, descripcion in CONTRASTES:
        diferencias = [
            perdida(i, decision(i.avisos, izquierda).accion)
            - perdida(i, decision(i.avisos, derecha).accion)
            for i in lote
        ]
        centro = mean(diferencias)
        margen = 1.96 * stdev(diferencias) / sqrt(len(diferencias))
        contrastes.append({
            "contraste": f"{izquierda} − {derecha}", "descripcion": descripcion,
            "delta": centro, "ic_inf": centro - margen, "ic_sup": centro + margen,
            "delta_exacto": exactos[izquierda]["perdida"] - exactos[derecha]["perdida"],
        })

    estratos = []
    for nombre, predicado in ESTRATOS.items():
        casos = {i: peso for i, peso in poblacion.items() if predicado(i)}
        n = sum(peso for i, peso in muestra.items() if predicado(i))
        for cfg in CONFIGURACIONES:
            estratos.append({
                "estrato": nombre, "config": cfg,
                "n_muestra": n, "masa_exacta": sum(casos.values()),
                **resumir(casos, cfg),
            })

    detalle = []
    for avisos in patrones():
        detalle.append({
            "avisos": etiqueta(avisos),
            "n_muestra": sum(muestra[Incidente(estado, avisos)] for estado in (False, True)),
            "masa_exacta": sum(poblacion[Incidente(estado, avisos)] for estado in (False, True)),
            "riesgo_comun": decision(avisos, "A").riesgo,
            "riesgo_especifico": decision(avisos, "C").riesgo,
            **{cfg: decision(avisos, cfg).accion for cfg in CONFIGURACIONES},
        })
    return resumen, contrastes, estratos, detalle


def figura_resultados(resumen: list, contrastes: list):
    import matplotlib.pyplot as plt

    colores = {"A": "#666B78", "B": "#007A76", "C": "#8863A5", "D": "#2458A6"}
    fig, (panel, efectos) = plt.subplots(
        1, 2, figsize=(10.8, 4.1), width_ratios=(1, 1.25), layout="constrained"
    )
    for fila in resumen:
        if fila["origen"] == "Exacto":
            cfg = fila["config"]
            xy = (fila["impacto"], fila["residual"])
            panel.scatter(*xy, s=65, color=colores[cfg], zorder=3)
            panel.annotate(cfg, xy, xytext=(7, 4), textcoords="offset points",
                           fontweight="bold", color=colores[cfg])
    panel.set(xlabel="Impacto medio sobre disponibilidad",
              ylabel="Riesgo residual en cuentas comprometidas",
              title="Seguridad y disponibilidad · medias exactas")
    panel.margins(0.18)
    efectos.axvline(0, lw=1, color="#7B7E87")
    for indice, fila in enumerate(contrastes):
        centro = fila["delta"]
        efectos.errorbar(centro, indice, xerr=fila["ic_sup"] - centro,
                         fmt="o", color="#2458A6", capsize=4, zorder=3)
        efectos.scatter(fila["delta_exacto"], indice + 0.17, marker="D", s=26,
                        color="#A74D12", label="Valor exacto" if indice == 0 else None)
    efectos.set_yticks(range(len(contrastes)), [fila["contraste"] for fila in contrastes])
    efectos.invert_yaxis()
    efectos.set(xlabel="Diferencia de pérdida social",
                title="Efectos emparejados · IC 95 %")
    efectos.legend(loc="lower left", frameon=False, fontsize=9)
    for eje in (panel, efectos):
        eje.spines[["top", "right"]].set_visible(False)
        eje.grid(alpha=0.24)
        eje.set_axisbelow(True)
    return fig


def exportar(destino: Path, resumen: list, contrastes: list, estratos: list, detalle: list):
    destino.mkdir(parents=True, exist_ok=True)
    for nombre, filas in (
        ("metricas", resumen), ("contrastes", contrastes),
        ("estratos", estratos), ("patrones", detalle),
    ):
        with (destino / f"{nombre}.csv").open("w", encoding="utf-8-sig", newline="") as salida:
            escritor = csv.DictWriter(salida, fieldnames=list(filas[0]))
            escritor.writeheader()
            escritor.writerows(filas)
    fig = figura_resultados(resumen, contrastes)
    fig.savefig(destino / "resultados.png", dpi=180)
    fig.savefig(destino / "resultados.pdf")
    return fig


if __name__ == "__main__":
    import matplotlib

    matplotlib.use("Agg")
    exportar(RESULTADOS / "piloto", *ejecutar())
