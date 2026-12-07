import csv
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from svrai.demostracion_gid import AZAR_RESPUESTA, ejecutar, simular_gid


class DemostracionGIDTest(TestCase):
    def test_discusion_aplicacion_y_verificacion_en_una_traza(self):
        traza = simular_gid()
        self.assertEqual([fila["orden"] for fila in traza], list(range(1, len(traza) + 1)))
        propuestas = [fila["accion"] for fila in traza if fila["tipo"] == "propuesta"]
        self.assertEqual(propuestas, ["bloquear", "limitar"])
        objeciones = {fila["emisor"] for fila in traza if fila["tipo"] == "objeta"}
        self.assertEqual(objeciones, {"Identidad", "Disponibilidad"})
        votos = {fila["emisor"] for fila in traza
                 if fila["ronda"] == 2 and fila["tipo"] == "acepta" and fila["accion"] == "limitar"}
        self.assertEqual(votos, {"Seguridad", "Identidad", "Disponibilidad"})
        aplicacion, resultado, verificacion = traza[-3:]
        self.assertEqual((aplicacion["tipo"], aplicacion["accion"]), ("aplicación", "limitar"))
        self.assertIn("compromiso inicial", resultado["justificacion"])
        self.assertEqual((verificacion["tipo"], verificacion["turno"]), ("verificación", 2))
        self.assertIn("contención confirmada", verificacion["justificacion"])

        # La deliberación depende de los avisos. El entorno determina el resultado.
        fallo = simular_gid(replace(AZAR_RESPUESTA, contencion=0.90))
        self.assertEqual(fallo[:-2], traza[:-2])
        self.assertIn("incidente activo", fallo[-1]["justificacion"])

    def test_exporta_la_misma_traza_que_muestra(self):
        with TemporaryDirectory() as carpeta, redirect_stdout(StringIO()) as salida:
            destino = Path(carpeta) / "gid" / "traza.csv"
            ejecutar(destino)
            with destino.open(encoding="utf-8-sig", newline="") as archivo:
                filas = list(csv.DictReader(archivo))
            self.assertEqual([fila["justificacion"] for fila in filas],
                             [fila["justificacion"] for fila in simular_gid()])
            self.assertTrue(all(fila["justificacion"] in salida.getvalue() for fila in filas))
