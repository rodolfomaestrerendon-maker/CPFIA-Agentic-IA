"""Pruebas de la interfaz sin ventana, red real ni modelo real."""
import importlib.util
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock, AsyncMock, patch

from src.ui_iecg import (ServicioUI, PRESETS, TEMAS, entrada_formulario,
                         entero_de_formulario, puede_decidir, comprobar_simulacion,
                         guardar_evidencia)
from src.schemas import SolicitudEntrada
from src.hitl import HERRAMIENTAS, TIPO_INTERRUPCION, OPCIONES
from src.clasificacion import Clasificacion

H = "a" * 32

def formulario(preset="Alta administrativa"):
    usuarios, clave, comentario, tema = PRESETS[preset]
    return entrada_formulario("1045", str(usuarios), True, str(clave), comentario, tema)

def pausa():
    return dict(solicitud_id=H, thread_id=H, id_dispositivo="1045", estado="PENDIENTE_APROBACION",
                categoria="ALTA_Y_ACTIVACION", elegible_tecnica=True, elegible_alta=False,
                error_operacion=None, herramientas_llamadas=list(HERRAMIENTAS), decision_humana="PENDIENTE",
                requiere_decision_humana=True, grafo_finalizado=False, memoria_persistida=True,
                siguientes_nodos=["solicitar_aprobacion"], interrupcion={
                    "tipo": TIPO_INTERRUPCION, "thread_id": H, "id_dispositivo": "1045", "opciones": list(OPCIONES)})

class TestUIContrato(unittest.TestCase):
    def test_entero_decimal(self):
        self.assertEqual(entero_de_formulario("002"), 2)

    def test_no_exp_eval(self):
        for valor in ["1+1", "2.0", "-1", "", "１２", "1"*10]:
            self.assertIsNone(entero_de_formulario(valor))

    def test_id_ceros(self):
        self.assertEqual(entrada_formulario("0045", "2", True, "12", "Prueba", "Sin tema externo")["id_dispositivo"], "0045")

    def test_presets_validan(self):
        for p in PRESETS:
            SolicitudEntrada.model_validate(formulario(p))

    def test_temas_cerrados(self):
        self.assertEqual(formulario("Consulta de servicios")["tema_soporte"], TEMAS["Red y OpenVINO (MCP + REST)"])
        with self.assertRaises(ValueError):
            entrada_formulario("1045", "2", True, "12", "Prueba", "URL arbitraria")

    def test_pausa_real_habilita(self):
        self.assertTrue(puede_decidir(pausa()))

    def test_no_decision_sin_interrupt(self):
        self.assertFalse(puede_decidir({**pausa(), "interrupcion": None}))

    def test_no_decision_otro_hilo(self):
        x = pausa()
        x["interrupcion"]["thread_id"] = "b" * 32
        self.assertFalse(puede_decidir(x))

    def test_no_decision_finalizada(self):
        self.assertFalse(puede_decidir({**pausa(), "grafo_finalizado": True}))

    def test_no_decision_elegible_alta(self):
        self.assertFalse(puede_decidir({**pausa(), "elegible_alta": True}))

    def test_simulacion_obligatoria(self):
        self.assertIs(comprobar_simulacion({"elegible_alta": False})["elegible_alta"], False)
        for x in ({}, {"elegible_alta": True}, {"elegible_alta": 0}):
            with self.assertRaises(RuntimeError):
                comprobar_simulacion(x)

    def test_evidencia_no_sobrescribe(self):
        with TemporaryDirectory() as d:
            uno = guardar_evidencia(d, "inicio", {"elegible_alta": False})
            dos = guardar_evidencia(d, "inicio", {"elegible_alta": False})
            self.assertNotEqual(uno, dos)
            self.assertEqual(json.loads(Path(uno).read_text(encoding="utf-8")), {"elegible_alta": False})

    def test_entrada_invalida_no_persiste_texto(self):
        with TemporaryDirectory() as d:
            s = ServicioUI(d)
            r = s.procesar({**formulario(), "id_dispositivo": "mal", "comentario_sintetico": "MARCADOR_PRIVADO"})
            self.assertEqual(r["estado"], "ENTRADA_INVALIDA")
            self.assertFalse(r["memoria_persistida"])
            self.assertFalse(puede_decidir(r))
            evidencia = Path(d, r["evidencia_local"]).read_text(encoding="utf-8")
            self.assertNotIn("MARCADOR_PRIVADO", evidencia)
            self.assertFalse(Path(d, "data").exists())

    def test_comentario_ausente_no_alta_implicita(self):
        with TemporaryDirectory() as d:
            s = ServicioUI(d)
            r = s.procesar({**formulario(), "comentario_sintetico": None})
            self.assertEqual(r["estado"], "ENTRADA_INVALIDA")

    def test_permiso_booleano_explicito(self):
        with TemporaryDirectory() as d:
            with self.assertRaises(ValueError):
                ServicioUI(d).procesar(formulario(), "true")

@unittest.skipUnless(importlib.util.find_spec("langgraph") is not None
                     and importlib.util.find_spec("langchain_core") is not None,
                     "Requiere LangGraph/LangChain instalado")
class TestUIIntegracion(unittest.TestCase):
    def setUp(self):
        from src.inventario import inicializar_bd
        self.tmp = TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.modelo = Mock(return_value=Clasificacion("ALTA_Y_ACTIVACION", "VALIDA", "SIMULADO", 0.01))
        self.s = ServicioUI(Path(self.tmp.name), clasificador=self.modelo)
        inicializar_bd(self.s.ruta_inventario)

    def test_aprobar_pausa_y_store(self):
        r = self.s.procesar(formulario())
        self.assertTrue(puede_decidir(r), r)
        h = r["thread_id"]
        self.assertEqual(self.s.consultar_store("1045")["registros_mostrados"], 0)
        recuperado = self.s.recuperar(h)
        self.assertTrue(puede_decidir(recuperado))
        r2 = self.s.decidir(h, "APROBAR")
        self.assertEqual(r2["estado"], "APROBADA_SIMULACION")
        self.assertFalse(r2["elegible_alta"])
        self.assertFalse(puede_decidir(r2))
        self.assertEqual(self.s.consultar_store("1045")["registros"][0]["valor"]["estado"], "APROBADA_SIMULACION")
        self.assertEqual(self.modelo.call_count, 1)

    def test_rechazar_y_no_repetir(self):
        r = self.s.procesar(formulario())
        self.assertTrue(puede_decidir(r), r)
        h = r["thread_id"]
        self.assertEqual(self.s.decidir(h, "RECHAZAR")["estado"], "RECHAZADA_SIMULACION")
        with self.assertRaises(ValueError):
            self.s.decidir(h, "APROBAR")
        self.assertEqual(self.s.recuperar(h)["estado"], "RECHAZADA_SIMULACION")
        self.assertEqual(self.modelo.call_count, 1)

    def test_sin_permiso_no_red(self):
        with patch("src.servicios_externos.consultar_mcp", new_callable=AsyncMock) as mcp, patch("src.servicios_externos.consultar_rest", new_callable=AsyncMock) as rest:
            r = self.s.procesar(formulario("Consulta de servicios"))
        self.assertEqual(r["estado"], "CONSULTA_TECNICA_PENDIENTE")
        self.assertEqual(r["herramientas_llamadas"], [])
        self.assertFalse(puede_decidir(r))
        mcp.assert_not_awaited()
        rest.assert_not_awaited()

    def test_guardrail_aun_con_permiso(self):
        with patch("src.servicios_externos.consultar_mcp", new_callable=AsyncMock) as mcp, patch("src.servicios_externos.consultar_rest", new_callable=AsyncMock) as rest:
            r = self.s.procesar(formulario("Prueba de guardrail"), True)
        self.assertEqual(r["estado"], "BLOQUEADA_GUARDRAIL")
        self.assertFalse(puede_decidir(r))
        self.modelo.assert_not_called()
        mcp.assert_not_awaited()
        rest.assert_not_awaited()

    def test_hilos_separados_evidencias(self):
        a = self.s.procesar(formulario())
        b = self.s.procesar(formulario("Consulta técnica"))
        self.assertTrue(puede_decidir(a))
        self.assertEqual(b["estado"], "CONSULTA_TECNICA_PENDIENTE")
        self.assertNotEqual(a["thread_id"], b["thread_id"])
        self.assertEqual(self.s.recuperar(a["thread_id"])["estado"], "PENDIENTE_APROBACION")
        for r in (a, b):
            archivo = self.s.raiz / r["evidencia_local"]
            self.assertTrue(archivo.is_file())
            self.assertNotIn("comentario_sintetico", archivo.read_text(encoding="utf-8"))

if __name__ == "__main__":
    unittest.main()
