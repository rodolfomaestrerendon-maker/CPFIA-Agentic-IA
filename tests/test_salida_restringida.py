"""Pruebas del contrato de salida y adaptador con inferencia simulada."""
import re
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import Mock, patch

from src.clasificacion import CODIGOS, REGEX_CODIGOS, parsear_codigo
from src.orquestador import OrquestadorLocal

class TestSalidaRestringida(unittest.TestCase):
    def test_codigos_exactos(self):
        for codigo, categoria in CODIGOS.items():
            with self.subTest(codigo=codigo):
                self.assertEqual(parsear_codigo(codigo), categoria)
                self.assertIsNotNone(re.fullmatch(REGEX_CODIGOS, codigo))

    def test_rechaza_respuestas_invalidas(self):
        for texto in ("", "0", "5", "12", "1. Alta", "1 o 2", "ALTA_Y_ACTIVACION",
                      "<think>1</think>", '"1"', None):
            with self.subTest(texto=texto):
                self.assertIsNone(parsear_codigo(texto))

    def ejecutar_simulado(self, salida=None, error=None):
        api = SimpleNamespace(
            StructuredOutputConfig=Mock(side_effect=lambda **kw: SimpleNamespace(**kw)),
            GenerationConfig=Mock(side_effect=lambda **kw: SimpleNamespace(**kw)),
            LLMPipeline=Mock(),
        )
        pipe = api.LLMPipeline.return_value
        if error is not None:
            pipe.generate.side_effect = error
        else:
            pipe.generate.return_value = SimpleNamespace(texts=[salida])
        with TemporaryDirectory() as tmp, patch.dict(sys.modules, {"openvino_genai": api}):
            ruta = Path(tmp)
            (ruta / "openvino_model.xml").touch()
            agente = OrquestadorLocal(ruta)
            resultado = agente("Solicito dar de alta mi dispositivo.")
        api.StructuredOutputConfig.assert_called_once_with(regex="[1-4]")
        config = api.GenerationConfig.call_args.kwargs
        self.assertFalse(config["do_sample"])
        self.assertEqual(config["structured_output_config"].regex, "[1-4]")
        return resultado, agente.ultimo_error_tipo

    def test_adaptador_alta(self):
        r, error = self.ejecutar_simulado("1")
        self.assertEqual((r.categoria, r.estado, error), ("ALTA_Y_ACTIVACION", "VALIDA", None))

    def test_adaptador_consulta(self):
        r, _ = self.ejecutar_simulado("2")
        self.assertEqual((r.categoria, r.estado), ("CONSULTA_TECNICA", "VALIDA"))

    def test_adaptador_ambiguo(self):
        r, _ = self.ejecutar_simulado("3")
        self.assertEqual((r.categoria, r.estado), ("AMBIGUO", "VALIDA"))

    def test_adaptador_fuera_de_alcance(self):
        r, _ = self.ejecutar_simulado("4")
        self.assertEqual((r.categoria, r.estado), ("FUERA_DE_ALCANCE", "VALIDA"))

    def test_adaptador_salida_invalida(self):
        r, _ = self.ejecutar_simulado("1 o 2")
        self.assertEqual((r.categoria, r.estado), ("AMBIGUO", "FORMATO_INVALIDO"))

    def test_adaptador_error(self):
        r, error = self.ejecutar_simulado(error=RuntimeError("dato no persistido"))
        self.assertEqual((r.categoria, r.estado, error), ("AMBIGUO", "ERROR_MODELO", "RuntimeError"))
