import sqlite3
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from src.inventario import (inicializar_bd, consultar_dispositivo, consultar_politica, abrir_lectura)
from src.dictamen import EvaluacionArgs, calcular_dictamen

class TestInventario(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.bd = Path(self.tmp.name) / "demo.sqlite3"
        inicializar_bd(self.bd)

    def test_registro(self):
        self.assertEqual(consultar_dispositivo(self.bd, "1045")["max_perfiles"], 3)

    def test_ausente(self):
        self.assertFalse(consultar_dispositivo(self.bd, "9999")["registrado"])

    def test_no_vigente(self):
        self.assertFalse(consultar_dispositivo(self.bd, "1047")["vigente"])

    def test_politica(self):
        self.assertEqual(consultar_politica(self.bd)["longitud_minima_clave"], 8)

    def test_idempotencia(self):
        inicializar_bd(self.bd)
        con = abrir_lectura(self.bd)
        try:
            self.assertEqual(con.execute("SELECT count(*) FROM inventario").fetchone()[0], 3)
            with self.assertRaises(sqlite3.OperationalError):
                con.execute("DELETE FROM inventario")
        finally:
            con.close()

    def dictamen(self, id_dispositivo, numero_usuarios, politica=None):
        return calcular_dictamen(EvaluacionArgs.model_validate(dict(
            id_dispositivo=id_dispositivo, numero_usuarios=numero_usuarios, red_configurada=True,
            clave_cumple_minimo=True, inventario=consultar_dispositivo(self.bd, id_dispositivo),
            politicas=politica or consultar_politica(self.bd),
        )))

    def test_dictamen_normal(self):
        self.assertTrue(self.dictamen("1045", 2)["elegible_tecnica"])

    def test_dictamen_limite(self):
        self.assertTrue(self.dictamen("1045", 3)["elegible_tecnica"])

    def test_dictamen_exceso(self):
        self.assertIn("LIMITE_PERFILES_EXCEDIDO", self.dictamen("1045", 4)["motivos"])

    def test_dictamen_inexistente(self):
        self.assertIn("DISPOSITIVO_NO_REGISTRADO", self.dictamen("9999", 2)["motivos"])

    def test_dictamen_no_vigente(self):
        self.assertIn("DISPOSITIVO_NO_VIGENTE", self.dictamen("1047", 1)["motivos"])

    def test_politica_incompatible(self):
        pol = {**consultar_politica(self.bd), "longitud_minima_clave": 12}
        self.assertFalse(self.dictamen("1045", 2, pol)["elegible_tecnica"])

if __name__ == "__main__":
    unittest.main()
