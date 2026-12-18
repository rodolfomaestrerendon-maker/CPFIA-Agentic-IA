"""Pruebas HTTP simuladas: ninguna consulta sale a Internet."""
import unittest

import httpx
from src.cliente_rest_iecg import (
    API_VERSION, HERRAMIENTA, LIMITE_BYTES, ErrorREST,
    repositorio_autorizado, consultar_rest, validar_metadatos, cuota_restante,
)

ESPERADO = repositorio_autorizado("openvino_genai")
SINTETICO = {
    "full_name": ESPERADO["full_name"], "html_url": ESPERADO["html_url"],
    "default_branch": "master", "private": False, "archived": False,
    "updated_at": "2026-01-01T12:00:00Z",
    "description": "texto remoto no autorizado para persistencia",
    "owner": {"login": "openvinotoolkit", "id": 1234},
}


class TestContratoREST(unittest.TestCase):
    def test_alias_valido(self):
        self.assertEqual(ESPERADO["api_url"], "https://api.github.com/repos/openvinotoolkit/openvino.genai")

    def test_alias_texto_libre(self):
        with self.assertRaisesRegex(ErrorREST, "REPOSITORIO_NO_AUTORIZADO"):
            repositorio_autorizado("https://example.com")

    def test_alias_no_string(self):
        with self.assertRaises(ErrorREST):
            repositorio_autorizado({"url": "https://example.com"})

    def test_proyeccion_allowlist(self):
        m = validar_metadatos(SINTETICO, ESPERADO)
        self.assertEqual(set(m), {"full_name", "html_url", "default_branch", "private", "archived", "updated_at"})
        self.assertNotIn("owner", m)

    def test_rechaza_privado(self):
        with self.assertRaises(ErrorREST):
            validar_metadatos({**SINTETICO, "private": True}, ESPERADO)

    def test_rechaza_tipo_private(self):
        with self.assertRaises(ErrorREST):
            validar_metadatos({**SINTETICO, "private": 0}, ESPERADO)

    def test_rechaza_url_alterada(self):
        with self.assertRaises(ErrorREST):
            validar_metadatos({**SINTETICO, "html_url": "https://github.com.example.com/repo"}, ESPERADO)

    def test_rechaza_fecha_invalida(self):
        with self.assertRaises(ErrorREST):
            validar_metadatos({**SINTETICO, "updated_at": "2026-99-99T25:00:00Z"}, ESPERADO)

    def test_rechaza_rama_invalida(self):
        with self.assertRaises(ErrorREST):
            validar_metadatos({**SINTETICO, "default_branch": "texto con espacios"}, ESPERADO)

    def test_cuota_no_valida(self):
        self.assertIsNone(cuota_restante({"x-ratelimit-remaining": "-1"}))
        self.assertEqual(cuota_restante({"x-ratelimit-remaining": "59"}), 59)


class TestClienteREST(unittest.IsolatedAsyncioTestCase):
    async def llamar(self, respuesta):
        llamadas = []
        def servidor(request):
            llamadas.append(request)
            return respuesta
        try:
            return await consultar_rest(transporte_prueba=httpx.MockTransport(servidor))
        finally:
            self.assertEqual(len(llamadas), 1)

    async def test_get_real_sdk_http_simulado(self):
        def servidor(req):
            self.assertEqual(req.method, "GET")
            self.assertEqual(str(req.url), ESPERADO["api_url"])
            self.assertEqual(req.content, b"")
            self.assertNotIn("authorization", req.headers)
            self.assertNotIn("cookie", req.headers)
            self.assertEqual(req.headers["x-github-api-version"], API_VERSION)
            return httpx.Response(200, json=SINTETICO, headers={"x-ratelimit-remaining": "59"})
        r = await consultar_rest(transporte_prueba=httpx.MockTransport(servidor))
        self.assertEqual(r["estado"], "REST_CONSULTA_OK")
        self.assertEqual(r["herramienta_llamada"], HERRAMIENTA)
        self.assertEqual(r["cuota_restante"], 59)
        self.assertFalse(r["respuesta_cruda_persistida"])

    async def test_rechaza_antes_de_conectar(self):
        def servidor(_):
            self.fail("No debe abrir conexión")
        with self.assertRaisesRegex(ErrorREST, "REPOSITORIO_NO_AUTORIZADO"):
            await consultar_rest("repo_privado", transporte_prueba=httpx.MockTransport(servidor))

    async def test_rate_limit_429(self):
        with self.assertRaisesRegex(ErrorREST, "LIMITE_API_REST"):
            await self.llamar(httpx.Response(429))

    async def test_rate_limit_403(self):
        with self.assertRaisesRegex(ErrorREST, "LIMITE_API_REST"):
            await self.llamar(httpx.Response(403, headers={"x-ratelimit-remaining": "0"}))

    async def test_403_denegado(self):
        with self.assertRaisesRegex(ErrorREST, "ACCESO_REST_DENEGADO"):
            await self.llamar(httpx.Response(403))

    async def test_404(self):
        with self.assertRaisesRegex(ErrorREST, "REPOSITORIO_NO_ENCONTRADO"):
            await self.llamar(httpx.Response(404))

    async def test_503(self):
        with self.assertRaisesRegex(ErrorREST, "SERVICIO_REST_NO_DISPONIBLE"):
            await self.llamar(httpx.Response(503))

    async def test_redireccion_bloqueada(self):
        with self.assertRaisesRegex(ErrorREST, "REDIRECCION_REST_NO_PERMITIDA"):
            await self.llamar(httpx.Response(301, headers={"location": "https://example.com"}))

    async def test_json_invalido(self):
        with self.assertRaisesRegex(ErrorREST, "RESPUESTA_REST_NO_JSON"):
            await self.llamar(httpx.Response(200, content=b"not JSON", headers={"content-type": "application/json"}))

    async def test_tipo_html(self):
        with self.assertRaisesRegex(ErrorREST, "RESPUESTA_REST_NO_JSON"):
            await self.llamar(httpx.Response(200, text="<html>error</html>", headers={"content-type": "text/html"}))

    async def test_respuesta_excesiva(self):
        with self.assertRaisesRegex(ErrorREST, "RESPUESTA_REST_EXCEDE_LIMITE"):
            await self.llamar(httpx.Response(200, content=b" " * (LIMITE_BYTES + 1),
                                            headers={"content-type": "application/json"}))

    async def test_timeout(self):
        def servidor(req):
            raise httpx.ReadTimeout("detalle no persistido", request=req)
        with self.assertRaisesRegex(ErrorREST, "TIEMPO_AGOTADO_REST"):
            await consultar_rest(transporte_prueba=httpx.MockTransport(servidor))

    async def test_error_conexion(self):
        def servidor(req):
            raise httpx.ConnectError("detalle no persistido", request=req)
        with self.assertRaisesRegex(ErrorREST, "ERROR_CONEXION_REST"):
            await consultar_rest(transporte_prueba=httpx.MockTransport(servidor))

    async def test_repositorio_distinto(self):
        with self.assertRaisesRegex(ErrorREST, "RESPUESTA_REST_INCOMPATIBLE"):
            await self.llamar(httpx.Response(200, json={**SINTETICO, "full_name": "otro/repo"}))


if __name__ == "__main__":
    unittest.main()
