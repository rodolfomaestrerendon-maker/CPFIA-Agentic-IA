import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from src.graph import construir_grafo
from src.inventario import inicializar_bd
from src.schemas import SolicitudEntrada
from src.state import crear_estado

class TestGrafo(unittest.TestCase):
    def setUp(self):
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.bd = Path(self.tmp.name) / "demo.sqlite3"
        inicializar_bd(self.bd)

    def ejecutar(self, longitud=12, identificador="1045", perfiles=2, ruta=None):
        solicitud = SolicitudEntrada.model_validate(dict(
            id_dispositivo=identificador, numero_usuarios=perfiles,
            red_configurada=True, longitud_clave=longitud
        ))
        r = construir_grafo(ruta or self.bd).invoke(crear_estado(solicitud, "DEMO"))
        self.assertFalse(r["elegible_alta"])
        return r

    def test_ruta_pendiente(self):
        r = self.ejecutar()
        self.assertEqual(r["estado"], "PENDIENTE_APROBACION")
        self.assertTrue(r["elegible_tecnica"])
        self.assertEqual(r["herramientas_llamadas"], [
            "consultar_inventario_iecg", "consultar_politicas_iecg", "evaluar_normativa_iecg"
        ])

    def test_ruta_bloqueada(self):
        r = self.ejecutar(longitud=6)
        self.assertEqual(r["estado"], "BLOQUEADA_REQUISITOS")
        self.assertEqual(r["herramientas_llamadas"], [])

    def test_ruta_ausente(self):
        self.assertEqual(self.ejecutar(identificador="9999")["estado"], "RECHAZADA_NORMATIVA")

    def test_ruta_exceso(self):
        self.assertIn("LIMITE_PERFILES_EXCEDIDO", self.ejecutar(perfiles=4)["motivos"])

    def test_ruta_no_vigente(self):
        self.assertIn("DISPOSITIVO_NO_VIGENTE", self.ejecutar(identificador="1047")["motivos"])

    def test_falla_bd(self):
        r = self.ejecutar(ruta=Path(self.tmp.name) / "no_existe.sqlite3")
        self.assertEqual(r["estado"], "BLOQUEADA_ERROR_DATOS")
        self.assertFalse(r["elegible_tecnica"])

    def test_mermaid(self):
        self.assertIn("consultar_politicas", construir_grafo(self.bd).get_graph().draw_mermaid())

if __name__ == "__main__":
    unittest.main()
