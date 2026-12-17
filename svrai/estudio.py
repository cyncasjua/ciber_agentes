"""Comparación emparejada y sensibilidad exacta sobre los 27 patrones informativos."""
from collections import Counter
from dataclasses import asdict, replace
from math import prod, sqrt
from statistics import mean, stdev

from svrai.configuracion import COSTES, ORIGINAL, REVISADO, PROB_AUSENCIA, etiqueta, patrones
from svrai.rutas import RESULTADOS, escribir
from svrai.simulacion_consenso import CONFIGURACIONES, GRUPOS, MECANISMOS, crear_lote, decidir_consenso

CONTRASTES = [
    (a, b, f"{CONFIGURACIONES[a][0]} frente a {CONFIGURACIONES[b][0]} · {fuente}")
    for fuente, codigos in GRUPOS.items()
    for a in codigos[3:] for b in codigos[:codigos.index(a)]
] + [
    (b, a, f"Fiabilidad específica frente a común · {nombre}")
    for nombre, a, b in zip(MECANISMOS, *GRUPOS.values(), strict=True)
]

DESTINO = RESULTADOS / "estudio"
ESCENARIOS = {
    "Original": ORIGINAL,
    "Revisado": REVISADO,
    "Respaldo limitar": replace(REVISADO, respaldo="limitar"),
    "Respaldo mayoría": replace(REVISADO, respaldo="mayoría"),
    "Respaldo riesgo": replace(REVISADO, respaldo="riesgo"),
    "Tolerancia ×0,5": replace(REVISADO, tolerancia=.5),
    "Tolerancia ×1,5": replace(REVISADO, tolerancia=1.5),
    "Impacto bloqueo 0,40": replace(REVISADO, impacto_bloqueo=.40),
    "Impacto bloqueo 0,90": replace(REVISADO, impacto_bloqueo=.90),
    "Residual límite 0,20": replace(REVISADO, residual_limite=.20),
    "Residual límite 0,50": replace(REVISADO, residual_limite=.50),
    "Prevalencia 0,10": replace(REVISADO, prevalencia=.10),
    "Prevalencia 0,50": replace(REVISADO, prevalencia=.50),
    "Precisión baja": replace(REVISADO, precisiones=(.75, .65, .50)),
    "Precisión alta": replace(REVISADO, precisiones=(.95, .85, .65)),
    "Abre Identidad": replace(REVISADO, inicia="Identidad"),
    "Abre Disponibilidad": replace(REVISADO, inicia="Disponibilidad"),
}


def ficha(caso):
    return {
        "incidente": caso.numero, "cuenta": caso.cuenta, "evento": caso.evento.accion,
        "comprometida": int(caso.evento.comprometida), "avisos": etiqueta(caso.avisos),
    }


def referencias(resumen):
    """Comprueba por métrica si el protocolo cae entre las tres decisiones directas."""
    for origen in ("Muestra", "Exacto"):
        datos = {f["config"]: f for f in resumen if f["origen"] == origen}
        for fuente, codigos in GRUPOS.items():
            for metrica in ("perdida", "residual", "intervencion_legitimas", "impacto"):
                valores = {k: datos[k][metrica] for k in codigos[:3]}
                bajo, alto = min(valores, key=valores.get), max(valores, key=valores.get)
                for k in codigos[3:]:
                    valor = datos[k][metrica]
                    yield dict(origen=origen, fuente=fuente, metrica=metrica,
                               directa_min=bajo, minimo=valores[bajo],
                               directa_max=alto, maximo=valores[alto], config=k, valor=valor,
                               dentro=valores[bajo] <= valor <= valores[alto])


def poblacion(e):
    """Marginaliza intento fallido y ausencia de intento, observacionalmente iguales."""
    for avisos in patrones():
        for y in (False, True):
            p = e.prevalencia if y else 1 - e.prevalencia
            yield avisos, y, p * prod(
                PROB_AUSENCIA if a is None else (1 - PROB_AUSENCIA) * (q if a == y else 1 - q)
                for a, q in zip(avisos, e.precisiones, strict=True))


def resolver_patrones(e):
    return {k: {a: decidir_consenso(a, k, escenario=e) for a in patrones()}
            for k in CONFIGURACIONES}


def medir(casos, mapa, e):
    suma = Counter()
    for avisos, y, peso in casos:
        d = mapa[avisos]
        r, impacto = e.efectos(d.accion)
        tipos = Counter(m.tipo for m in d.registro)
        valores = dict(total=1, comprometidas=y, legitimas=not y,
                       residual=r*y, impacto=impacto, perdida=(r*y+impacto)/2,
                       intervencion_legitimas=not y and d.accion != "monitorizar",
                       brier=(d.riesgo-y)**2, rondas=d.rondas, entradas=len(d.registro),
                       envios=d.envios, intercambios=d.intercambios,
                       acuerdo=d.estado == "consenso", unanime=d.apoyos == 3,
                       dos_votos=d.apoyos == 2, respaldo=d.estado == "sin consenso",
                       propuestas=tipos["propuesta"], objeciones=tipos["objeta"],
                       contrapropuestas=tipos["contrapropuesta"])
        for campo, valor in valores.items():
            suma[campo] += peso * valor
        suma[d.accion] += peso
    denominadores = {"residual": "comprometidas", "intervencion_legitimas": "legitimas"}
    campos = [k for k in suma if k not in (*COSTES, "total", "comprometidas", "legitimas")]
    return {k: suma[k] / suma[denominadores.get(k, "total")] for k in (*campos, *COSTES)}


def fila(c, k, d):
    r, impacto = REVISADO.efectos(d.accion)
    estado = ("respaldo" if d.estado == "sin consenso" else
              "directa" if d.apoyos is None else f"acuerdo {d.apoyos}/3")
    return dict(incidente=c.numero, config=k, riesgo=d.riesgo, accion=d.accion, estado=estado,
                rondas=d.rondas, entradas=len(d.registro), envios=d.envios,
                perdida=(r*c.evento.comprometida+impacto)/2)


def ejecutar(destino=DESTINO):
    destino.mkdir(parents=True, exist_ok=True)
    lote = crear_lote()
    muestra = [(c.avisos, c.evento.comprometida, 1) for c in lote]
    base = resolver_patrones(REVISADO)
    filas, sensibilidad = [], []
    for nombre, e in ESCENARIOS.items():
        mapas = base if e == REVISADO else resolver_patrones(e)
        exactos = list(poblacion(e))
        for k, mapa in mapas.items():
            datos = medir(exactos, mapa, e)
            cambios = sum(p for a, _, p in exactos if mapa[a].accion != base[k][a].accion)
            sensibilidad.append(dict(escenario=nombre, config=k, cambio_accion=cambios, **datos))
            if e in (ORIGINAL, REVISADO):
                filas.append(dict(modelo=nombre, config=k, origen="Exacto", **datos))
                filas.append(dict(modelo=nombre, config=k, origen="Muestra",
                                  **medir(muestra, mapa, e)))
    principal = [f for f in filas if f["modelo"] == "Revisado"]
    exactas = {f["config"]: f["perdida"] for f in principal if f["origen"] == "Exacto"}
    decisiones = [fila(c, k, mapa[c.avisos]) for c in lote for k, mapa in base.items()]
    perdidas = {(f["incidente"], f["config"]): f["perdida"] for f in decisiones}
    contrastes = []
    for a, b, titulo in CONTRASTES:
        delta = [perdidas[c.numero, a] - perdidas[c.numero, b] for c in lote]
        media = mean(delta)
        margen = 1.96 * stdev(delta) / sqrt(len(delta))
        contrastes.append(dict(contraste=f"{a} − {b}", descripcion=titulo, delta=media,
                               ic_inf=media-margen, ic_sup=media+margen,
                               exacto=exactas[a]-exactas[b]))
    escribir(destino/"parametros.csv", (dict(escenario=n, **asdict(e)) for n,e in ESCENARIOS.items()))
    escribir(destino/"sensibilidad.csv", sensibilidad)
    escribir(destino/"metricas.csv", filas)
    escribir(destino/"referencias.csv", referencias(principal))
    escribir(destino/"eventos.csv", map(ficha, lote))
    escribir(destino/"decisiones.csv", decisiones)
    escribir(destino/"contrastes.csv", contrastes)
    # El diálogo depende solo de los avisos y la política. Se almacena una vez por patrón.
    escribir(destino/"dialogos.csv", (
        dict(config=k, avisos=etiqueta(a), **asdict(m))
        for k, mapa in base.items() for a,d in mapa.items() for m in d.registro))
    return filas, sensibilidad, contrastes


if __name__ == "__main__":
    ejecutar()
