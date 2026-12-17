"""Demostración por consola y visor local de los diálogos ya calculados."""
import json
from argparse import ArgumentParser
from pathlib import Path

from svrai.estudio import ESCENARIOS
from svrai.rutas import MEMORIAS
from svrai.simulacion_consenso import CONFIGURACIONES, GRUPOS, crear_lote, decidir_consenso
from svrai.configuracion import etiqueta, patrones


def comparar(avisos, fuente, escenario, procesos=False):
    for k in GRUPOS[fuente][3:]:
        d = decidir_consenso(avisos, k, escenario=escenario, procesos=procesos)
        yield dict(nombre=CONFIGURACIONES[k][0], codigo=k, riesgo=d.riesgo,
                   accion=d.accion, apoyo=d.apoyos, rondas=d.rondas, envios=d.envios,
                   registro=[[m.ronda, m.emisor, m.tipo, m.accion, m.justificacion]
                             for m in d.registro])


def visor():
    casos = [[etiqueta(c.avisos), c.evento.comprometida] for c in crear_lote()]
    datos = {n: {f: {etiqueta(a): list(comparar(a, f, ESCENARIOS[n])) for a in patrones()}
                 for f in GRUPOS} for n in ("Revisado", "Original")}
    plantilla = Path(__file__).with_name("visor.html").read_text(encoding="utf-8")
    MEMORIAS.mkdir(exist_ok=True, parents=True)
    (MEMORIAS/"comparador.html").write_text(
        plantilla.replace("__DATOS__", json.dumps([casos, datos], ensure_ascii=False)),
        encoding="utf-8")


if __name__ == "__main__":
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--incidente", type=int, default=33)
    parser.add_argument("--fuente", choices=GRUPOS, default="Específica")
    parser.add_argument("--escenario", choices=ESCENARIOS, default="Revisado")
    parser.add_argument("--procesos", action="store_true")
    parser.add_argument("--visor", action="store_true")
    args = parser.parse_args()
    if args.visor:
        visor()
    else:
        lote = crear_lote()
        if not 1 <= args.incidente <= len(lote):
            parser.error("Incidente fuera del lote")
        caso = lote[args.incidente-1]
        if args.escenario.startswith(("Precisión", "Prevalencia")):
            print("Se reutilizan los avisos del lote original con los nuevos parámetros de inferencia.")
        print(caso.cuenta, etiqueta(caso.avisos), args.fuente, args.escenario)
        for d in comparar(caso.avisos, args.fuente, ESCENARIOS[args.escenario], args.procesos):
            print(f"\n{d['nombre']} · {d['rondas']} rondas · {d['envios']} envíos")
            for r, emisor, tipo, accion, texto in d["registro"]:
                print(f"R{r} · {emisor} · {tipo} {accion} · {texto}")
            print("Medida final", d["accion"])
        print("Estado real", "comprometida" if caso.evento.comprometida else "legítima")
