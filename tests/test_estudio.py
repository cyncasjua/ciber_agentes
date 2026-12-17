import csv
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from dataclasses import replace
from itertools import permutations

from svrai.agentes import Identidad, Seguridad
from svrai.comparar import comparar
from svrai.estudio import referencias
from svrai.estudio import ejecutar, ESCENARIOS, ORIGINAL, REVISADO, medir, poblacion, resolver_patrones
from svrai.simulacion_consenso import crear_lote, decidir_consenso, elegir_aprobacion
from svrai.configuracion import COSTES, patrones


class Estudio(unittest.TestCase):
    def test_coste_condicional_solo_identidad(self):
        for clase, factor in [(Identidad, .25), (Seguridad, 1)]:
            a = clase()
            a.riesgo = .75
            a.escenario = REVISADO
            self.assertAlmostEqual(a.coste("limitar"),
                                   a.peso_seguridad*.75*.35 + (1-a.peso_seguridad)*.20*factor)

    def test_distribuciones_y_regresion(self):
        for e in ESCENARIOS.values():
            casos = list(poblacion(e))
            self.assertAlmostEqual(sum(p for _, _, p in casos), 1)
            self.assertAlmostEqual(sum(p for _, y, p in casos if y), e.prevalencia)
        # Valores teóricos del modelo original, obtenidos antes de la revisión.
        mapas = resolver_patrones(ORIGINAL)
        for k, perdida in {"D": .1380, "J": .1128, "L": .1060}.items():
            valores = medir(poblacion(ORIGINAL), mapas[k], ORIGINAL)
            self.assertAlmostEqual(valores["perdida"], perdida, places=4)

    def test_aprobacion_no_depende_de_identidad_ni_del_orden(self):
        mapas = resolver_patrones(REVISADO)
        self.assertTrue(any(mapas["F"][a].accion != mapas["L"][a].accion for a in patrones()))
        for k in ("K", "L"):
            for d in mapas[k].values():
                recuento = {}
                for accion in COSTES:
                    votos = [m for m in d.registro if m.tipo in ("acepta", "objeta")
                             and m.accion == accion]
                    recuento[accion] = (sum(m.tipo == "acepta" for m in votos),
                                         sum(m.coste for m in votos))
                for orden in permutations(recuento.items()):
                    self.assertEqual(elegir_aprobacion(dict(orden), REVISADO), d.accion)

    def test_respaldo_conserva_votos_y_se_aplica_solo_si_falla(self):
        for a in patrones():
            d = decidir_consenso(a, "D", escenario=REVISADO)
            for regla in ("limitar", "mayoría", "riesgo"):
                e = replace(REVISADO, respaldo=regla)
                otro = decidir_consenso(a, "D", escenario=e)
                self.assertEqual(d.registro[:-1], otro.registro[:-1])
                self.assertEqual(d.estado, otro.estado)
                if d.apoyos:
                    self.assertEqual(d, otro)
                elif regla == "limitar":
                    self.assertEqual(otro.accion, "limitar")
                elif regla == "mayoría":
                    self.assertEqual(otro.accion, decidir_consenso(a, "J", escenario=e).accion)
                else:
                    self.assertEqual(otro.accion, min(COSTES, key=lambda x:
                                     d.riesgo * COSTES[x][0] + COSTES[x][1]))

    def test_transporte_y_medicion(self):
        for k in ("F", "D", "J", "L"):
            traza = []
            d = decidir_consenso((True,)*3, k, escenario=REVISADO, procesos=True, intercambios=traza)
            self.assertEqual(d, decidir_consenso((True,)*3, k, escenario=REVISADO))
            self.assertEqual(d.envios, 2 * len(traza))
            self.assertEqual(len({m.pid_defensor for m in traza}), 3)
            self.assertEqual(d.envios, 8 if k == "F" else 12 + 6*d.rondas)

    def test_preferencia_directa(self):
        for k in "AECFGH":
            d = decidir_consenso(crear_lote(1)[0].avisos, k, escenario=REVISADO)
            self.assertEqual(d.accion, d.registro[-1].preferida)
            self.assertEqual(d.envios, 8)
            self.assertEqual(d.rondas, 0)

    def test_exportacion_y_resultados_revisados(self):
        with TemporaryDirectory() as carpeta:
            destino = Path(carpeta)
            filas, sensibilidad, contrastes = ejecutar(destino)
            self.assertEqual(len(sensibilidad), len(ESCENARIOS)*12)
            self.assertEqual(len(contrastes), 30)
            with (destino/"decisiones.csv").open(encoding="utf-8-sig") as f:
                decisiones = list(csv.DictReader(f))
            self.assertEqual(len({(r["incidente"], r["config"]) for r in decisiones}), 24000)
            for fila in filas:
                self.assertAlmostEqual(fila["acuerdo"], fila["unanime"] + fila["dos_votos"])
                if fila["rondas"]:
                    self.assertAlmostEqual(fila["acuerdo"] + fila["respaldo"], 1)
                if fila["modelo"] == "Revisado" and fila["origen"] == "Muestra":
                    perdidas = [float(r["perdida"]) for r in decisiones if r["config"] == fila["config"]]
                    self.assertAlmostEqual(sum(perdidas)/len(perdidas), fila["perdida"])

    def test_decisiones_en_casos_del_visor(self):
        lote = crear_lote(33)
        for modelo, numero, esperadas in (
            (REVISADO, 2, ["monitorizar", "limitar", "monitorizar"]),
            (ORIGINAL, 7, ["monitorizar", "limitar", "limitar"]),
            (ORIGINAL, 33, ["monitorizar", "limitar", "limitar"]),
            (REVISADO, 33, ["monitorizar", "bloquear", "bloquear"]),
        ):
            casos = comparar(lote[numero-1].avisos, "Común", modelo)
            self.assertEqual([d["accion"] for d in casos], esperadas)

    def test_ausencia_de_fuga_del_estado_real_en_el_visor(self):
        lote = crear_lote()
        a = lote[15]
        b = next(c for c in lote if c.avisos == a.avisos and
                 c.evento.comprometida != a.evento.comprometida)
        self.assertEqual(list(comparar(a.avisos, "Común", REVISADO)),
                         list(comparar(b.avisos, "Común", REVISADO)))

    def test_coste_comunicacion_por_regla(self):
        for k, mapa in resolver_patrones(REVISADO).items():
            for d in mapa.values():
                self.assertEqual(d.envios, 8 if not d.rondas else 12 + 6*d.rondas)
                if k in "KL":
                    self.assertEqual(d.envios, 30)
                    self.assertEqual(len(d.registro), 20)

    def test_denominadores_de_metricas(self):
        casos = [((None,)*3, True, 1), ((True,)*3, False, 3)]
        mapa = resolver_patrones(REVISADO)["C"]
        datos = medir(casos, mapa, REVISADO)
        self.assertEqual(datos["residual"], .35)
        self.assertEqual(datos["intervencion_legitimas"], 1)
        self.assertAlmostEqual(datos["perdida"], (.275 + 3*.375)/4)

    def test_intervalos_de_las_decisiones_individuales(self):
        mapas = resolver_patrones(REVISADO)
        filas = [dict(config=k, origen=origen, **medir(poblacion(REVISADO), mapa, REVISADO))
                 for k, mapa in mapas.items() for origen in ("Muestra", "Exacto")]
        limites = list(referencias(filas))
        self.assertEqual(len(limites), 48)
        self.assertTrue(all(r["valor"] > r["maximo"] and not r["dentro"]
                            for r in limites if r["config"]=="D" and r["metrica"]=="residual"))

    def test_iniciador_no_cambia_aprobacion(self):
        mapas = resolver_patrones(REVISADO)
        for nombre in ("Abre Identidad", "Abre Disponibilidad"):
            otro = resolver_patrones(ESCENARIOS[nombre])
            for k in ("K", "L"):
                self.assertEqual(otro[k], mapas[k])

    def test_fuentes_con_fiabilidad_distinta(self):
        for avisos in patrones():
            riesgos = [decidir_consenso(avisos, k, escenario=REVISADO).riesgo for k in "CFHDJL"]
            self.assertEqual(len(set(riesgos)), 1)
        self.assertNotEqual(decidir_consenso((True, None, None), "A").riesgo,
                            decidir_consenso((True, None, None), "C").riesgo)
