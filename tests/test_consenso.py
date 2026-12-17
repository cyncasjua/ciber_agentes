from unittest import TestCase

from svrai.agentes import Identidad
from svrai.configuracion import NUM_CUENTAS, ORIGINAL, REVISADO, patrones, posterior
from svrai.estudio import fila, poblacion
from svrai.negociacion import AgenteNegociador, Evidencias, Propuesta
from svrai.simulacion_consenso import (
    LIMITE_RONDAS, RESPALDO, Caso, EventoAtacante, crear_lote, decidir_consenso,
)


class ConsensoTest(TestCase):
    def test_un_defensor_recalcula_su_voto_con_evidencia_distinta(self):
        defensor = AgenteNegociador(Identidad(), False, 0.04)
        propuesta = Propuesta("limitar", frozenset({"limitar"}))

        baja = defensor.recibir(Evidencias((("Seguridad", False), ("Disponibilidad", False)), False))
        rechazo = defensor.recibir(propuesta)
        alta = defensor.recibir(Evidencias((("Seguridad", True), ("Disponibilidad", True)), False))
        acuerdo = defensor.recibir(propuesta)

        self.assertLess(baja.riesgo, alta.riesgo)
        self.assertEqual((baja.alegato.accion, alta.alegato.accion), ("monitorizar", "limitar"))
        self.assertFalse(rechazo.acepta)
        self.assertEqual(rechazo.alternativa.accion, "monitorizar")
        self.assertTrue(acuerdo.acepta)
        self.assertIsNone(acuerdo.alternativa)

    def test_lote_compartido_reproducible_y_con_estado_coherente(self):
        lote = crear_lote()
        self.assertEqual(lote, crear_lote())
        self.assertEqual(len({c.cuenta for c in lote}), NUM_CUENTAS)
        self.assertTrue(all(c.evento.accion == "intento simulado"
                            for c in lote if c.evento.comprometida))
        self.assertTrue(any(c.evento.accion == "sin intento" and True in c.avisos for c in lote))
        masa = list(poblacion(REVISADO))
        self.assertEqual(len(masa), 54)
        self.assertAlmostEqual(sum(peso for _, _, peso in masa), 1)

    def test_votos_unanimes_rondas_acotadas_y_propuestas_unicas(self):
        for avisos in patrones():
            for cfg in ("B", "D"):
                with self.subTest(avisos=avisos, cfg=cfg):
                    d = decidir_consenso(avisos, cfg, escenario=REVISADO)
                    propuestas = [m.accion for m in d.registro if m.tipo == "propuesta"]
                    self.assertEqual(len(propuestas), len(set(propuestas)))
                    self.assertEqual(d.rondas, len(propuestas))
                    self.assertLessEqual(d.rondas, LIMITE_RONDAS)
                    for ronda, accion in enumerate(propuestas, 1):
                        votos = [m for m in d.registro if m.ronda == ronda
                                 and m.tipo in ("acepta", "objeta")]
                        self.assertEqual({m.emisor for m in votos},
                                         {"Seguridad", "Identidad", "Disponibilidad"})
                        self.assertEqual(len(votos), 3)
                        self.assertTrue(all(m.accion == accion for m in votos))
                        self.assertTrue(all((m.sobrecoste <= m.tolerancia + 1e-12)
                                            == (m.tipo == "acepta") for m in votos))
                    self.assertEqual(d.estado == "consenso",
                                     all(m.tipo == "acepta" for m in votos))
                    if d.estado == "sin consenso":
                        self.assertEqual(d.accion, RESPALDO)
                        self.assertFalse(any(m.tipo == "consenso" for m in d.registro))

    def test_estado_real_solo_interviene_en_evaluacion(self):
        avisos = (False, True, True)
        d = decidir_consenso(avisos, "B", escenario=REVISADO)
        self.assertEqual(d.accion, "limitar")
        for estado, perdida in [(True, .275), (False, .1)]:
            caso = Caso(1, "cuenta-0001", EventoAtacante("intento simulado", estado), avisos)
            self.assertAlmostEqual(fila(caso, "B", d)["perdida"], perdida)

    def test_ausencia_de_informacion(self):
        for ponderar in (False, True):
            self.assertAlmostEqual(posterior((None,)*3, ponderar, REVISADO), .30)

    def test_bayes_ejemplo_de_la_memoria(self):
        self.assertAlmostEqual(posterior((True, None, None), True, REVISADO), 17/24)
        self.assertAlmostEqual(posterior((False, True, True), False, REVISADO), 129/248)

    def test_incidente_33_en_ambos_modelos(self):
        avisos = crear_lote(33)[-1].avisos
        for e, medida in [(ORIGINAL, "limitar"), (REVISADO, "bloquear")]:
            for k in ("I", "K"):
                self.assertEqual(decidir_consenso(avisos, k, escenario=e).accion, medida)
