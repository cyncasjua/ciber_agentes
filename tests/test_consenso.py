import csv
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from svrai.experimento_consenso import (
    contrafactuales, ejecutar, exportar, poblacion_exacta, registro_caso, resolver,
)
from svrai.simulacion_consenso import LIMITE_RONDAS, RESPALDO, Caso, EventoAtacante, crear_lote
from svrai.simulacion_piloto import CONFIGURACIONES, NUM_CUENTAS, patrones


class ConsensoTest(TestCase):
    def test_lote_compartido_reproducible_y_con_estado_coherente(self):
        lote = crear_lote()
        self.assertEqual(lote, crear_lote())
        self.assertEqual(len({c.cuenta for c in lote}), NUM_CUENTAS)
        self.assertTrue(all(c.evento.accion == "intento simulado"
                            for c in lote if c.evento.comprometida))
        self.assertTrue(any(c.evento.accion == "sin intento" and True in c.avisos for c in lote))
        masa = poblacion_exacta()
        self.assertEqual(len(masa), 81)
        self.assertAlmostEqual(sum(peso for _, peso in masa), 1)

    def test_votos_unanimes_rondas_acotadas_y_propuestas_unicas(self):
        for avisos in patrones():
            for cfg, (negociar, _) in CONFIGURACIONES.items():
                with self.subTest(avisos=avisos, cfg=cfg):
                    d = resolver(avisos, cfg)
                    propuestas = [m.accion for m in d.registro if m.tipo == "propuesta"]
                    self.assertEqual(len(propuestas), len(set(propuestas)))
                    self.assertEqual(d.rondas, len(propuestas))
                    self.assertLessEqual(d.rondas, LIMITE_RONDAS)
                    if not negociar:
                        self.assertEqual(d.estado, "decisión directa")
                        self.assertFalse(propuestas)
                        continue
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

    def test_revelacion_posterior_y_distincion_contrafactual(self):
        avisos = (False, True, True)
        eventos = (EventoAtacante("intento simulado", True),
                   EventoAtacante("intento simulado", False))
        a, b = [Caso(1, "cuenta-0001", e, avisos) for e in eventos]
        self.assertEqual(registro_caso(a, "B")[:-1], registro_caso(b, "B")[:-1])
        self.assertNotEqual(registro_caso(a, "B")[-1], registro_caso(b, "B")[-1])
        opciones = {fila["accion"]: fila for fila in contrafactuales(b, "B")}
        self.assertEqual([opciones[a]["perdida_real"] for a in opciones], [0, 0.1, 0.375])
        self.assertTrue(opciones["limitar"]["aplicada"])
        self.assertEqual(resolver((True, True, True), "D").estado, "sin consenso")

    def test_exportaciones_completas_y_transcripcion_fiel(self):
        datos = ejecutar()
        lote, _, _, _, (caso, cfg) = datos
        self.assertEqual((caso.numero, cfg), (16, "B"))
        with TemporaryDirectory() as carpeta:
            destino = Path(carpeta)
            exportar(*datos, destino=destino)

            def leer(nombre):
                with (destino / f"{nombre}.csv").open(encoding="utf-8-sig", newline="") as f:
                    return list(csv.DictReader(f))

            self.assertEqual(len(leer("eventos")), len(lote))
            decisiones = leer("decisiones")
            self.assertEqual(len(decisiones), 4 * len(lote))
            intervenciones = leer("intervenciones")
            self.assertEqual(len(intervenciones), sum(int(f["mensajes"]) for f in decisiones))
            transcripcion = leer("transcripcion")
            self.assertEqual([f["tipo"] for f in transcripcion],
                             [m.tipo for m in registro_caso(caso, cfg)])
            for f in intervenciones:
                if f["incidente"] == str(caso.numero) and f["config"] == cfg:
                    self.assertEqual(f["justificacion"], transcripcion[int(f["orden"])]["justificacion"])
