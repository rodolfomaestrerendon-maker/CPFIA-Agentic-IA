"""Pruebas sin internet. Incluye tráfico real del SDK con HTTP simulado."""
import json
from types import SimpleNamespace
import unittest

import httpx
from mcp import types
from src.cliente_mcp_iecg import (
    ENDPOINT, HERRAMIENTA, TEMAS, ErrorMCP, consulta_autorizada,
    consultar_mcp, ejecutar_sesion, extraer_enlaces, validar_esquema,
)

ESQUEMA = {"type": "object", "properties": {"query": {"type": "string"}}, "required": ["query"]}


def herramienta(nombre=HERRAMIENTA, esquema=ESQUEMA):
    return types.Tool(name=nombre, inputSchema=esquema)


def respuesta(texto="https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/ipconfig",
              error=False):
    return types.CallToolResult(content=[types.TextContent(type="text", text=texto)], isError=error)


class SesionSimulada:
    def __init__(self, herramientas=None, resultado=None):
        self.herramientas = herramientas if herramientas is not None else [herramienta()]
        self.resultado = resultado if resultado is not None else respuesta()
        self.llamadas = []
    async def initialize(self):
        self.llamadas.append("initialize")
        return SimpleNamespace(protocolVersion="2025-06-18")
    async def list_tools(self, cursor=None):
        self.llamadas.append("list_tools")
        return types.ListToolsResult(tools=self.herramientas)
    async def call_tool(self, nombre, arguments):
        self.llamadas.append((nombre, arguments))
        return self.resultado


class TestContratoMCP(unittest.TestCase):
    def test_tema_predefinido(self):
        self.assertEqual(consulta_autorizada("red_windows"), TEMAS["red_windows"])

    def test_rechaza_texto_libre(self):
        with self.assertRaisesRegex(ErrorMCP, "TEMA_NO_AUTORIZADO"):
            consulta_autorizada("consulta con identificador 1045")

    def test_esquema_valido(self):
        validar_esquema(ESQUEMA, TEMAS["red_windows"])

    def test_esquema_incompatible(self):
        with self.assertRaisesRegex(ErrorMCP, "ESQUEMA_MCP_INCOMPATIBLE"):
            validar_esquema({"type": "object", "properties": {"text": {"type": "string"}}}, "texto")

    def test_parametro_adicional_requerido(self):
        with self.assertRaises(ErrorMCP):
            validar_esquema({**ESQUEMA, "required": ["query", "secret"]}, "texto")

    def test_limite_esquema(self):
        with self.assertRaises(ErrorMCP):
            validar_esquema({"type": "object", "properties": {"query": {"type": "string", "maxLength": 2}}}, "texto")

    def test_solo_enlaces_learn(self):
        r = respuesta("https://learn.microsoft.com/x?a=b#z https://example.com/x "
                      "https://learn.microsoft.com.ejemplo.com/x https://learn.microsoft.com/x")
        self.assertEqual(extraer_enlaces(r), ["https://learn.microsoft.com/x"])

    def test_limite_enlaces(self):
        r = respuesta(" ".join(f"https://learn.microsoft.com/doc/{i}" for i in range(10)))
        self.assertEqual(len(extraer_enlaces(r)), 5)

    def test_referencia_estructurada(self):
        r = types.CallToolResult(content=[], structuredContent={"url": "https://learn.microsoft.com/doc"})
        self.assertEqual(extraer_enlaces(r), ["https://learn.microsoft.com/doc"])


class TestSesionMCP(unittest.IsolatedAsyncioTestCase):
    async def test_secuencia_y_argumentos(self):
        s = SesionSimulada(herramientas=[herramienta("otra"), herramienta()])
        r = await ejecutar_sesion(s, "red_windows")
        self.assertEqual(s.llamadas, ["initialize", "list_tools", (HERRAMIENTA, {"query": TEMAS["red_windows"]})])
        self.assertEqual(r["estado"], "MCP_CONSULTA_OK")
        self.assertFalse(r["contenido_remoto_persistido"])

    async def test_herramienta_ausente(self):
        s = SesionSimulada(herramientas=[herramienta("otra")])
        with self.assertRaisesRegex(ErrorMCP, "HERRAMIENTA_MCP_NO_DISPONIBLE"):
            await ejecutar_sesion(s, "red_windows")
        self.assertEqual(s.llamadas, ["initialize", "list_tools"])

    async def test_error_herramienta(self):
        with self.assertRaisesRegex(ErrorMCP, "ERROR_HERRAMIENTA_MCP"):
            await ejecutar_sesion(SesionSimulada(resultado=respuesta("error", True)), "red_windows")

    async def test_sin_enlaces_no_es_exito_verificado(self):
        r = await ejecutar_sesion(SesionSimulada(resultado=respuesta("sin referencias")), "red_windows")
        self.assertEqual(r["estado"], "MCP_RESPUESTA_SIN_ENLACES")

    async def test_tema_invalido_no_conecta(self):
        def prohibido(request):
            self.fail("No debía abrir conexión")
        with self.assertRaisesRegex(ErrorMCP, "TEMA_NO_AUTORIZADO"):
            await consultar_mcp("dato libre", transporte_prueba=httpx.MockTransport(prohibido))

    async def test_protocolo_sdk_http_simulado(self):
        llamadas = []
        def servidor(request):
            self.assertEqual(str(request.url), ENDPOINT)
            self.assertNotIn("authorization", request.headers)
            self.assertEqual(request.method, "POST")
            mensaje = json.loads(request.content)
            metodo = mensaje["method"]
            llamadas.append(metodo)
            if metodo.startswith("notifications/"):
                return httpx.Response(202)
            if metodo == "initialize":
                datos = {"protocolVersion": mensaje["params"]["protocolVersion"],
                         "capabilities": {"tools": {}}, "serverInfo": {"name": "servidor_prueba", "version": "1"}}
            elif metodo == "tools/list":
                datos = {"tools": [herramienta().model_dump(by_alias=True, exclude_none=True)]}
            elif metodo == "tools/call":
                self.assertEqual(mensaje["params"]["name"], HERRAMIENTA)
                self.assertEqual(mensaje["params"]["arguments"], {"query": TEMAS["red_windows"]})
                datos = respuesta().model_dump(by_alias=True, exclude_none=True)
            else:
                self.fail(f"Método inesperado: {metodo}")
            return httpx.Response(200, json={"jsonrpc": "2.0", "id": mensaje["id"], "result": datos})
        r = await consultar_mcp("red_windows", transporte_prueba=httpx.MockTransport(servidor))
        self.assertEqual(r["estado"], "MCP_CONSULTA_OK")
        self.assertIn("initialize", llamadas)
        self.assertIn("tools/list", llamadas)
        self.assertEqual(llamadas.count("tools/call"), 1)


if __name__ == "__main__":
    unittest.main()
