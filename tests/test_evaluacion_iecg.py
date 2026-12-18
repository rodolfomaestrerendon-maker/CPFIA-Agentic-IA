"""Pruebas de la matriz y de su criterio de aceptación; sin inferencia ni red."""
import unittest
from collections import Counter
from src.evaluacion_iecg import CASOS, criterios, entrada, resumir_por_caso, LOCALES, EXTERNAS
from src.schemas import SolicitudEntrada
from pydantic import ValidationError

POR_ID = {c.id: c for c in CASOS}


class TestEvaluacionIECG(unittest.TestCase):
    def test_nueve_casos_tres_por_tipo(self):
        self.assertEqual(Counter(c.tipo for c in CASOS), {"NORMAL": 3, "LIMITE": 3, "ERROR": 3})
        self.assertEqual(len(POR_ID), 9)

    def test_esquemas(self):
        for c in CASOS:
            if c.id == "E1":
                with self.assertRaises(ValidationError):
                    SolicitudEntrada.model_validate(entrada(c))
            else:
                SolicitudEntrada.model_validate(entrada(c))

    def test_caso_limite_perfiles(self):
        self.assertEqual(POR_ID["L1"].perfiles, 3)
        self.assertTrue(POR_ID["L1"].pendiente)
        self.assertEqual(POR_ID["L1"].herramientas, LOCALES)

    def test_clave_inferior(self):
        c = POR_ID["L2"]
        self.assertEqual(c.longitud, 7)
        self.assertEqual(c.herramientas, ())

    def test_externos_flags(self):
        self.assertTrue(POR_ID["N3"].externos)
        self.assertEqual(POR_ID["N3"].herramientas, EXTERNAS)
        self.assertFalse(POR_ID["L3"].externos)
        self.assertEqual(POR_ID["E3"].escenario, "CUOTA_REST")

    def test_rechaza_alta_real_entrada_invalida(self):
        c = POR_ID["E1"]
        resultado = criterios(c, {"estado": "ENTRADA_INVALIDA", "herramientas_llamadas": [], "elegible_alta": True}, {}, 0, False, False, False)
        self.assertFalse(all(resultado.values()))

    def test_error_validacion_aprueba_correctamente(self):
        c = POR_ID["E1"]
        resultado = criterios(c, {"estado": "ENTRADA_INVALIDA", "herramientas_llamadas": [], "elegible_alta": False}, {}, 0, False, False, False)
        self.assertTrue(all(resultado.values()))

    def test_fallo_no_convertido_en_exito(self):
        c = POR_ID["N2"]
        self.assertFalse(all(criterios(c, {"estado": "ERROR_EVALUACION"}, {}, 0, False, False, False).values()))

    def test_estado_correcto_no_basta(self):
        c = POR_ID["N2"]
        resultado = criterios(c, {"estado": c.estado, "elegible_alta": False}, {}, 1, True, False, False)
        self.assertFalse(all(resultado.values()))

    def test_traza_externa_obligatoria(self):
        c = POR_ID["N3"]
        resultado = criterios(c, {"estado": c.estado, "herramientas_llamadas": list(EXTERNAS),
                                  "elegible_alta": False, "estado_servicios_externos": "COMPLETADO",
                                  "resultado_mcp": {"estado": "MCP_CONSULTA_OK"},
                                  "resultado_rest": {"estado": "REST_CONSULTA_OK"},
                                  "modelo_intencion": "local", "estado_salida_modelo": "VALIDA"},
                             {"grafo_finalizado": True, "requiere_decision_humana": False}, 8, True, False, False)
        self.assertFalse(resultado["traza_externa"])

    def test_estabilidad_estado_no_implica_exito(self):
        filas = [{"caso": "N1", "obtenido": "ERROR", "aprobado": False} for _ in range(2)]
        r = resumir_por_caso(filas)[0]
        self.assertTrue(r["estable_estado"])
        self.assertEqual(r["aprobadas"], 0)

    def test_estado_inestable(self):
        filas = [{"caso": "N1", "obtenido": e, "aprobado": True} for e in ["A", "B"]]
        self.assertFalse(resumir_por_caso(filas)[0]["estable_estado"])


if __name__ == "__main__":
    unittest.main()
