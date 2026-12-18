"""Controles de resiliencia sin conexiones ni dependencias del grafo."""
import unittest
from unittest.mock import AsyncMock, Mock, patch
from src.resiliencia_servicios import (
    MCP_NOMBRE, REST_NOMBRE, NO_AUTORIZADA, verificar_invocacion,
    depurar_resultado, clasificar_resultado, invocar_con_auditoria, finalizar_con_auditoria,
)
from src.servicios_externos import ejecutar_mcp

PLAN = (MCP_NOMBRE, REST_NOMBRE)
MCP = {"estado": "MCP_CONSULTA_OK", "conexion_mcp": True,
       "version_protocolo": "2025-11-25", "herramienta_remota": "microsoft_docs_search",
       "referencias": ["https://learn.microsoft.com/en-us/windows/test"]}
REST = {"estado": "REST_CONSULTA_OK", "conexion_rest": True, "codigo_http": 200, "metodo_http": "GET",
        "metadatos": {"full_name": "openvinotoolkit/openvino.genai",
                      "html_url": "https://github.com/openvinotoolkit/openvino.genai",
                      "default_branch": "master", "private": False, "archived": False,
                      "updated_at": "2026-01-01T00:00:00Z"}}


class TestResilienciaContrato(unittest.TestCase):
    def test_orden_correcto(self):
        self.assertTrue(verificar_invocacion(PLAN, list(PLAN), [], MCP_NOMBRE))
        self.assertTrue(verificar_invocacion(PLAN, list(PLAN), [MCP_NOMBRE], REST_NOMBRE))

    def test_orden_incorrecto(self):
        self.assertFalse(verificar_invocacion(PLAN, list(PLAN), [], REST_NOMBRE))

    def test_repeticion(self):
        self.assertFalse(verificar_invocacion(PLAN, list(PLAN), [MCP_NOMBRE], MCP_NOMBRE))

    def test_presupuesto(self):
        self.assertFalse(verificar_invocacion(PLAN, list(PLAN), list(PLAN), REST_NOMBRE))

    def test_plan_alterado(self):
        self.assertFalse(verificar_invocacion(PLAN, [REST_NOMBRE], [], REST_NOMBRE))

    def test_plan_no_autorizado(self):
        self.assertFalse(verificar_invocacion((), list(PLAN), [], MCP_NOMBRE))

    def test_llamadas_locales_incompatibles(self):
        self.assertFalse(verificar_invocacion(PLAN, list(PLAN), ["consultar_inventario_iecg"], MCP_NOMBRE))

    def test_solo_una_herramienta(self):
        self.assertTrue(verificar_invocacion((REST_NOMBRE,), [REST_NOMBRE], [], REST_NOMBRE))

    def test_mcp_proyeccion(self):
        self.assertEqual(depurar_resultado(MCP_NOMBRE, {**MCP, "crudo": "no persistir"}), MCP)

    def test_rest_proyeccion(self):
        self.assertEqual(depurar_resultado(REST_NOMBRE, {**REST, "crudo": "no persistir"}), REST)

    def test_mcp_enlace_ajeno(self):
        r = depurar_resultado(MCP_NOMBRE, {**MCP, "referencias": ["https://example.invalid/x"]})
        self.assertEqual(r, {"estado": "RESPUESTA_MCP_INVALIDA"})

    def test_error_desconocido(self):
        self.assertEqual(depurar_resultado(REST_NOMBRE, {"estado": "texto no autorizado"}), {"estado": "RESPUESTA_REST_INVALIDA"})

    def test_error_restringido(self):
        self.assertEqual(depurar_resultado(REST_NOMBRE, {"estado": "LIMITE_API_REST", "codigo_http": 429,
                                                        "mensaje": "no persistir"}),
                         {"estado": "LIMITE_API_REST", "codigo_http": 429})

    def test_no_invocar_sin_permiso(self):
        tool = Mock(); tool.name = MCP_NOMBRE
        r, a = invocar_con_auditoria(tool, {"tema": "red_windows"}, "resultado_mcp",
                                   "ERROR_CONEXION_MCP", autorizada=False)
        tool.invoke.assert_not_called()
        self.assertEqual(r["resultado_mcp"]["estado"], NO_AUTORIZADA)
        self.assertEqual(a["invocaciones"], 0)

    def test_argumento_no_autorizado(self):
        tool = Mock(); tool.name = MCP_NOMBRE
        _, a = invocar_con_auditoria(tool, {"tema": "red_windows", "dato": "demo"}, "resultado_mcp",
                                   "ERROR_CONEXION_MCP", autorizada=True)
        tool.invoke.assert_not_called()
        self.assertEqual(a["invocaciones"], 0)

    def test_invocar_una_vez(self):
        tool = Mock(); tool.name = MCP_NOMBRE; tool.invoke.return_value = MCP
        r, a = invocar_con_auditoria(tool, {"tema": "red_windows"}, "resultado_mcp",
                                   "ERROR_CONEXION_MCP", autorizada=True)
        tool.invoke.assert_called_once_with({"tema": "red_windows"})
        self.assertEqual(r["resultado_mcp"], MCP)
        self.assertEqual((a["invocaciones"], a["reintentos"], a["tipo_resultado"]), (1, 0, "OK"))

    def test_excepcion_sin_reintento(self):
        tool = Mock(); tool.name = REST_NOMBRE; tool.invoke.side_effect = RuntimeError("no persistir")
        r, a = invocar_con_auditoria(tool, {"repositorio": "openvino_genai"}, "resultado_rest",
                                   "ERROR_CONEXION_REST", autorizada=True)
        tool.invoke.assert_called_once()
        self.assertEqual(r, {"resultado_rest": {"estado": "ERROR_CONEXION_REST"}})
        self.assertEqual(a["reintentos"], 0)
        self.assertEqual(a["tipo_resultado"], "DISPONIBILIDAD")

    def test_timeout_mcp(self):
        with patch("src.servicios_externos.consultar_mcp", AsyncMock(side_effect=TimeoutError)):
            self.assertEqual(ejecutar_mcp("red_windows"), {"estado": "TIEMPO_AGOTADO_MCP"})

    def test_clasificacion_errores(self):
        self.assertEqual(clasificar_resultado(REST_NOMBRE, "LIMITE_API_REST"), "LIMITE_USO")
        self.assertEqual(clasificar_resultado(MCP_NOMBRE, "TIEMPO_AGOTADO_MCP"), "TIEMPO_ESPERA")

    def test_traza_inconsistente_no_exito(self):
        r = finalizar_con_auditoria(list(PLAN), list(PLAN), [], MCP, REST)
        self.assertFalse(r["traza_externa_verificada"])
        self.assertEqual(r["estado"], "CONSULTA_TECNICA_PENDIENTE")

    def test_traza_verificada(self):
        a = [{"herramienta": n, "invocaciones": 1, "reintentos": 0, "estado": r["estado"]}
             for n, r in zip(PLAN, (MCP, REST))]
        r = finalizar_con_auditoria(list(PLAN), list(PLAN), a, MCP, REST)
        self.assertTrue(r["traza_externa_verificada"])
        self.assertEqual(r["estado_servicios_externos"], "COMPLETADO")


if __name__ == "__main__":
    unittest.main()
