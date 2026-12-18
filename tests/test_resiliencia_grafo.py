"""Pruebas con LangGraph/SQLite temporales y clientes/modelo simulados."""
import unittest
from probar_resiliencia import ejecutar_escenario


class TestResilienciaGrafo(unittest.TestCase):
    def verificar(self, nombre):
        r = ejecutar_escenario(nombre)
        self.assertTrue(r["resultado_verificado"], r)
        self.assertFalse(r["elegible_alta"])

    def test_ambos_ok(self):
        self.verificar("ambos_ok")
    def test_mcp_timeout(self):
        self.verificar("mcp_timeout")
    def test_rest_cuota(self):
        self.verificar("rest_cuota")
    def test_ambos_caidos(self):
        self.verificar("ambos_caidos")
    def test_respuesta_invalida(self):
        self.verificar("respuesta_invalida")
    def test_sin_permiso(self):
        self.verificar("sin_permiso")
    def test_guardrail(self):
        self.verificar("guardrail")


if __name__ == "__main__":
    unittest.main()
