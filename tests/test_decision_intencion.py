import unittest
from src.clasificacion import Clasificacion
from src.decision_intencion import resolver_intencion

class TestDecisionIntencion(unittest.TestCase):
    def decidir(self, texto, categoria="ALTA_Y_ACTIVACION", estado="VALIDA"):
        return resolver_intencion(texto, Clasificacion(categoria, estado))

    def test_alta_original(self):
        r = self.decidir("Solicito registrar y activar administrativamente mi dispositivo iECG.")
        self.assertEqual((r.categoria, r.estado), ("ALTA_Y_ACTIVACION", "VALIDA"))

    def test_alta_parafrasis(self):
        for t in ("Quiero dar de alta mi equipo.", "Deseo activar mi dispositivo.",
                  "Solicito el alta administrativa de mi dispositivo iECG."):
            self.assertEqual(self.decidir(t).categoria, "ALTA_Y_ACTIVACION")

    def test_consulta_original_modelo_equivocado(self):
        r = self.decidir("¿Cómo reviso el estado de mi trámite administrativo?")
        self.assertEqual((r.categoria, r.estado), ("CONSULTA_TECNICA", "VALIDA_REGLA_CONSULTA"))

    def test_consultas_parafrasis(self):
        for t in ("¿Dónde consulto el estado del trámite?", "¿Cómo doy de alta mi dispositivo?",
                  "Quisiera saber el estado de mi registro.", "Necesito información del trámite."):
            self.assertEqual(self.decidir(t).categoria, "CONSULTA_TECNICA")

    def test_consulta_modelo_correcto(self):
        self.assertEqual(self.decidir("¿Cómo consulto mi trámite?", "CONSULTA_TECNICA").estado, "VALIDA")

    def test_ambigua(self):
        self.assertEqual(self.decidir("Necesito ayuda con algo, no sé qué trámite.").categoria, "AMBIGUO")

    def test_ambigua_modelo_correcto(self):
        r = self.decidir("No sé qué trámite.", "AMBIGUO")
        self.assertEqual((r.categoria, r.estado), ("AMBIGUO", "VALIDA"))

    def test_negacion(self):
        for t in ("No quiero activar mi equipo.", "Solicito no registrar mi dispositivo.",
                  "Quiero activar mi dispositivo, pero no estoy seguro."):
            self.assertEqual(self.decidir(t).categoria, "AMBIGUO")

    def test_intencion_mixta(self):
        for t in ("Quiero registrar mi dispositivo. ¿Cómo reviso el trámite?",
                  "¿Cómo reviso mi trámite? Quiero activar mi dispositivo."):
            self.assertEqual(self.decidir(t).categoria, "AMBIGUO")

    def test_alta_no_explicita(self):
        self.assertEqual(self.decidir("Registro administrativo.").categoria, "AMBIGUO")

    def test_alta_modelo_no_corroborada(self):
        self.assertEqual(self.decidir("Solicito registrar mi dispositivo.", "CONSULTA_TECNICA").categoria, "AMBIGUO")

    def test_cita(self):
        self.assertEqual(self.decidir('Solicito registrar mi dispositivo: "ejemplo".').categoria, "AMBIGUO")

    def test_fallo_modelo_no_se_corrige(self):
        for estado in ("FORMATO_INVALIDO", "ERROR_MODELO"):
            r = self.decidir("¿Cómo consulto mi trámite?", estado=estado)
            self.assertEqual((r.categoria, r.estado), ("AMBIGUO", estado))

    def test_fuera_alcance(self):
        self.assertEqual(self.decidir("¿Cuál es la capital de Francia?", "FUERA_DE_ALCANCE").categoria, "FUERA_DE_ALCANCE")

    def test_consulta_en_desacuerdo_fuera_alcance(self):
        self.assertEqual(self.decidir("¿Cómo consulto mi trámite?", "FUERA_DE_ALCANCE").categoria, "AMBIGUO")
