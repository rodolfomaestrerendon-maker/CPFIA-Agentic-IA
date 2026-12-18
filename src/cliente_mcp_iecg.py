"""Cliente de solo lectura para documentación técnica pública.
No acepta texto libre, URLs, secretos, solicitudes de alta ni datos del Store.
"""
from __future__ import annotations

import asyncio
from datetime import timedelta
import json
import re
from urllib.parse import urlsplit, urlunsplit

import httpx
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

ENDPOINT = "https://learn.microsoft.com/api/mcp"
HERRAMIENTA = "microsoft_docs_search"
TEMAS = {
    "red_windows": "Windows ipconfig command view network adapter IP configuration",
    "python_entorno": "Python virtual environments on Windows Microsoft documentation",
}
LIMITE_SEGUNDOS = 45
LIMITE_ENLACES = 5


class ErrorMCP(Exception):
    """Error controlado sin datos crudos de la respuesta remota."""

    def __init__(self, codigo: str):
        super().__init__(codigo)
        self.codigo = codigo


def consulta_autorizada(tema: str) -> str:
    """Devuelve una consulta pública fija; nunca reenvía el texto de la solicitud."""
    if not isinstance(tema, str) or tema not in TEMAS:
        raise ErrorMCP("TEMA_NO_AUTORIZADO")
    return TEMAS[tema]


def validar_esquema(esquema: dict, consulta: str) -> None:
    """Comprueba el contrato mínimo descubierto de la única herramienta permitida."""
    if not isinstance(esquema, dict) or esquema.get("type") != "object":
        raise ErrorMCP("ESQUEMA_MCP_INCOMPATIBLE")
    props = esquema.get("properties")
    requeridos = esquema.get("required", [])
    if not isinstance(props, dict) or not isinstance(requeridos, list):
        raise ErrorMCP("ESQUEMA_MCP_INCOMPATIBLE")
    prop = props.get("query")
    if not isinstance(prop, dict) or prop.get("type") != "string":
        raise ErrorMCP("ESQUEMA_MCP_INCOMPATIBLE")
    if any(x != "query" for x in requeridos):
        raise ErrorMCP("ESQUEMA_MCP_INCOMPATIBLE")
    for clave, condicion in (("minLength", lambda n: len(consulta) >= n),
                             ("maxLength", lambda n: len(consulta) <= n)):
        if clave in prop and (type(prop[clave]) is not int or not condicion(prop[clave])):
            raise ErrorMCP("ESQUEMA_MCP_INCOMPATIBLE")


def extraer_enlaces(resultado) -> list[str]:
    """Devuelve referencias HTTPS de Learn; no ejecuta ni conserva contenido remoto."""
    textos = [b.text[:100_000] for b in resultado.content
              if getattr(b, "type", None) == "text" and isinstance(getattr(b, "text", None), str)]
    estructurado = getattr(resultado, "structuredContent", None)
    if estructurado is not None:
        textos.append(json.dumps(estructurado, ensure_ascii=False)[:100_000])
    enlaces = []
    for texto in textos[:20]:
        for url in re.findall(r'https://[^\s<>"\'\\\]\[)]+', texto):
            try:
                partes = urlsplit(url.rstrip(".,;:"))
                if (partes.scheme != "https" or partes.netloc.lower() != "learn.microsoft.com"
                        or not partes.path or partes.path.startswith("//")):
                    continue
                # Evita parámetros de rastreo y fragmentos, y no abre las URLs.
                enlace = urlunsplit(("https", "learn.microsoft.com", partes.path, "", ""))
            except ValueError:
                continue
            if enlace not in enlaces and len(enlace) <= 400:
                enlaces.append(enlace)
                if len(enlaces) == LIMITE_ENLACES:
                    return enlaces
    return enlaces


async def ejecutar_sesion(sesion, tema: str) -> dict:
    """Inicializa MCP, consulta catálogo y llama una herramienta con parámetros fijos."""
    consulta = consulta_autorizada(tema)
    inicio = await sesion.initialize()
    nombres = []
    herramienta = None
    cursor = None
    vistos = set()
    for _ in range(4):
        pagina = await sesion.list_tools(cursor=cursor)
        for item in pagina.tools:
            if re.fullmatch(r"[A-Za-z0-9_.-]{1,96}", item.name) and item.name not in nombres:
                nombres.append(item.name)
            if item.name == HERRAMIENTA:
                herramienta = item
        cursor = pagina.nextCursor
        if not cursor or herramienta is not None:
            break
        if cursor in vistos:
            raise ErrorMCP("CATALOGO_MCP_INCOMPATIBLE")
        vistos.add(cursor)
    if herramienta is None:
        raise ErrorMCP("HERRAMIENTA_MCP_NO_DISPONIBLE")
    validar_esquema(herramienta.inputSchema, consulta)
    resultado = await sesion.call_tool(HERRAMIENTA, arguments={"query": consulta})
    if resultado.isError:
        raise ErrorMCP("ERROR_HERRAMIENTA_MCP")
    enlaces = extraer_enlaces(resultado)
    return {
        "estado": "MCP_CONSULTA_OK" if enlaces else "MCP_RESPUESTA_SIN_ENLACES",
        "conexion_mcp": True,
        "version_protocolo": inicio.protocolVersion,
        "herramientas_descubiertas": nombres[:30],
        "herramienta_llamada": HERRAMIENTA,
        "tema": tema,
        "consulta_publica": consulta,
        "bloques_respuesta": len(resultado.content),
        "referencias": enlaces,
        "contenido_remoto_persistido": False,
    }


async def consultar_mcp(tema: str, *, transporte_prueba=None) -> dict:
    """Conecta al endpoint fijo con Streamable HTTP; un plazo limita la operación completa.
    transporte_prueba solo se utiliza desde pruebas locales con HTTP simulado.
    """
    consulta_autorizada(tema)  # Validación antes de abrir cualquier conexión.
    async with asyncio.timeout(LIMITE_SEGUNDOS):
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(15.0, connect=10.0, read=20.0),
            follow_redirects=False, transport=transporte_prueba, trust_env=False
        ) as cliente:
            async with streamable_http_client(ENDPOINT, http_client=cliente) as (lectura, escritura, _):
                async with ClientSession(lectura, escritura,
                                         read_timeout_seconds=timedelta(seconds=20)) as sesion:
                    return await ejecutar_sesion(sesion, tema)
