import unittest
from itertools import permutations

from svrai.estudio import CONTRASTES
from svrai.simulacion_consenso import decidir_consenso as resolver
from svrai.simulacion_consenso import DEFENSORES, GRUPOS, RESPALDO, elegir_aprobacion
from svrai.configuracion import patrones


class Protocolos(unittest.TestCase):
    def test_decisiones_y_umbrales_en_todos_los_patrones(self):
        for avisos in patrones():
            for codigos in GRUPOS.values():
                u = resolver(avisos, codigos[3])
                favoritas = {m.emisor: m.accion for m in u.registro
                             if m.tipo == "preferencia inicial"}
                for nombre, k in zip(DEFENSORES, codigos[:3], strict=True):
                    d = resolver(avisos, k)
                    self.assertEqual((d.accion, d.rondas, d.registro[-1].emisor),
                                     (favoritas[nombre], 0, nombre))
                    self.assertEqual(d.riesgo, u.riesgo)
                for k, umbral in zip(codigos[3:5], (3, 2), strict=True):
                    d = resolver(avisos, k)
                    self.assertEqual(d.riesgo, u.riesgo)
                    for ronda in range(1, d.rondas + 1):
                        votos = [m for m in d.registro if m.ronda == ronda
                                 and m.tipo in ("acepta", "objeta")]
                        self.assertEqual(len(votos), 3)
                        aprobado = sum(m.tipo == "acepta" for m in votos) >= umbral
                        self.assertEqual(aprobado, ronda == d.rondas and d.estado == "consenso")
                        if aprobado:
                            self.assertEqual(d.accion, votos[0].accion)
                    if d.estado == "sin consenso":
                        self.assertEqual(d.accion, RESPALDO)

    def test_dos_votos_en_protocolos_secuenciales(self):
        for u, m in (("B", "I"), ("D", "J")):
            self.assertEqual(resolver((True,) * 3, u).estado, "sin consenso")
            self.assertEqual(resolver((True,) * 3, m).accion, "limitar")

    def test_contrastes(self):
        pares = {(a, b) for a, b, _ in CONTRASTES}
        self.assertEqual(len(pares), 30)
        self.assertTrue({("I", "B"), ("J", "D")} <= pares)

    def test_aprobacion_completa_y_sin_dependencia_del_orden(self):
        for avisos in patrones():
            for grupo in GRUPOS.values():
                d = resolver(avisos, grupo[5])
                self.assertEqual((d.rondas, len(d.registro)), (3, 20))
                recuento = {}
                for accion in ("monitorizar", "limitar", "bloquear"):
                    votos = [m for m in d.registro if m.accion == accion
                             and m.tipo in ("acepta", "objeta")]
                    self.assertEqual({v.emisor for v in votos}, set(DEFENSORES))
                    recuento[accion] = (sum(v.tipo == "acepta" for v in votos),
                                        sum(v.coste for v in votos))
                for orden in permutations(recuento.items()):
                    self.assertEqual(elegir_aprobacion(dict(orden)), d.accion)

    def test_regresion_solo_modelo_original(self):
        for avisos in patrones():
            for grupo in GRUPOS.values():
                self.assertEqual(resolver(avisos, grupo[5]).accion,
                                 resolver(avisos, grupo[1]).accion)

    def test_prioridades_y_falta_de_mayoria(self):
        elegir = elegir_aprobacion
        self.assertEqual(elegir({"limitar": (2, .2), "monitorizar": (3, .3)}), "monitorizar")
        self.assertEqual(elegir({"monitorizar": (2, .5), "limitar": (2, .4)}), "limitar")
        self.assertEqual(elegir({"limitar": (2, .4), "monitorizar": (2, .4)}), "monitorizar")
        self.assertIsNone(elegir({"limitar": (1, .1), "monitorizar": (1, .2)}))
