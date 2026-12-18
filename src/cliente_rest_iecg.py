"""Cliente GitHub de solo lectura para metadatos públicos previamente autorizados.

No admite URL libre, tokens, comandos, datos iECG ni operaciones de escritura.
"""
from __future__ import annotations

import asyncio
from datetime import datetime
import json
import re

import httpx

REPOSITORIOS = {
    "openvino_genai": {
        "full_name": "openvinotoolkit/openvino.genai",
        "html_url": "https://github.com/openvinotoolkit/openvino.genai",
        "api_url": "https://api.github.com/repos/openvinotoolkit/openvino.genai",
    },
}
API_VERSION = "2026-03-10"
HERRAMIENTA = "consultar_repositorio_openvino"
LIMITE_BYTES = 128 * 1024
LIMITE_SEGUNDOS = 20


class ErrorREST(Exception):
    """Error controlado, sin cuerpo de respuesta ni URL aportada por usuario."""

    def __init__(self, codigo: str, codigo_http: int | None = None):
        super().__init__(codigo)
        self.codigo = codigo
        self.codigo_http = codigo_http


def repositorio_autorizado(alias: str) -> dict:
    if not isinstance(alias, str) or alias not in REPOSITORIOS:
        raise ErrorREST("REPOSITORIO_NO_AUTORIZADO")
    return REPOSITORIOS[alias].copy()


def validar_estado_http(status: int, headers) -> None:
    """Falla de forma cerrada. No reintenta ni sigue redirecciones."""
    if status == 200:
        return
    if status == 429 or (status == 403 and
                         (headers.get("x-ratelimit-remaining") == "0" or
                          headers.get("retry-after") is not None)):
        codigo = "LIMITE_API_REST"
    elif status == 403:
        codigo = "ACCESO_REST_DENEGADO"
    elif status == 404:
        codigo = "REPOSITORIO_NO_ENCONTRADO"
    elif 300 <= status < 400:
        codigo = "REDIRECCION_REST_NO_PERMITIDA"
    elif 500 <= status < 600:
        codigo = "SERVICIO_REST_NO_DISPONIBLE"
    else:
        codigo = "ERROR_HTTP_REST"
    raise ErrorREST(codigo, status)


def validar_metadatos(datos, esperado: dict) -> dict:
    """Proyecta exclusivamente campos públicos y acotados de la respuesta esperada."""
    if (not isinstance(datos, dict) or datos.get("full_name") != esperado["full_name"]
            or datos.get("html_url") != esperado["html_url"] or datos.get("private") is not False):
        raise ErrorREST("RESPUESTA_REST_INCOMPATIBLE", 200)
    rama = datos.get("default_branch")
    actualizado = datos.get("updated_at")
    archivado = datos.get("archived")
    if (not isinstance(rama, str) or not re.fullmatch(r"[A-Za-z0-9._/-]{1,100}", rama)
            or not isinstance(actualizado, str)
            or not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z", actualizado)
            or type(archivado) is not bool):
        raise ErrorREST("RESPUESTA_REST_INCOMPATIBLE", 200)
    try:
        datetime.fromisoformat(actualizado.replace("Z", "+00:00"))
    except ValueError:
        raise ErrorREST("RESPUESTA_REST_INCOMPATIBLE", 200) from None
    return {
        "full_name": esperado["full_name"],
        "html_url": esperado["html_url"],
        "default_branch": rama,
        "private": False,
        "archived": archivado,
        "updated_at": actualizado,
    }


def cuota_restante(headers) -> int | None:
    valor = headers.get("x-ratelimit-remaining")
    if isinstance(valor, str) and re.fullmatch(r"[0-9]{1,6}", valor):
        return int(valor)
    return None


async def consultar_rest(alias: str = "openvino_genai", *, transporte_prueba=None) -> dict:
    """GET fijo HTTPS, sin autorización; timeout total y respuesta limitada.

    transporte_prueba se usa en pruebas automatizadas HTTP sin conexión externa.
    """
    esperado = repositorio_autorizado(alias)  # Antes de cualquier conexión.
    try:
        async with asyncio.timeout(LIMITE_SEGUNDOS):
            async with httpx.AsyncClient(
                timeout=httpx.Timeout(10.0, connect=5.0),
                follow_redirects=False, trust_env=False, transport=transporte_prueba,
                headers={
                    "Accept": "application/vnd.github+json",
                    "X-GitHub-Api-Version": API_VERSION,
                    "User-Agent": "iECG-Agent-Local-Demo/3.6.3",
                },
            ) as cliente:
                async with cliente.stream("GET", esperado["api_url"]) as r:
                    validar_estado_http(r.status_code, r.headers)
                    tipo = r.headers.get("content-type", "").split(";", 1)[0].strip().lower()
                    if tipo != "application/json" and not (tipo.startswith("application/") and tipo.endswith("+json")):
                        raise ErrorREST("RESPUESTA_REST_NO_JSON", r.status_code)
                    contenido = bytearray()
                    async for bloque in r.aiter_bytes(chunk_size=8192):
                        if len(contenido) + len(bloque) > LIMITE_BYTES:
                            raise ErrorREST("RESPUESTA_REST_EXCEDE_LIMITE", r.status_code)
                        contenido.extend(bloque)
                    try:
                        datos = json.loads(contenido)
                    except (ValueError, UnicodeError, RecursionError):
                        raise ErrorREST("RESPUESTA_REST_NO_JSON", r.status_code) from None
                    metadatos = validar_metadatos(datos, esperado)
                    return {
                        "estado": "REST_CONSULTA_OK",
                        "conexion_rest": True,
                        "codigo_http": 200,
                        "metodo_http": "GET",
                        "version_api_solicitada": API_VERSION,
                        "herramienta_llamada": HERRAMIENTA,
                        "repositorio_autorizado": alias,
                        "metadatos": metadatos,
                        "cuota_restante": cuota_restante(r.headers),
                        "respuesta_cruda_persistida": False,
                    }
    except (TimeoutError, httpx.TimeoutException):
        raise ErrorREST("TIEMPO_AGOTADO_REST") from None
    except httpx.HTTPError:
        raise ErrorREST("ERROR_CONEXION_REST") from None
