"""Política de acceso exterior y herramientas públicas acotadas, sin datos iECG."""
import asyncio
from datetime import datetime
import re
from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict
from src.clasificacion import normalizar
from src.cliente_mcp_iecg import consultar_mcp, ErrorMCP
from src.cliente_rest_iecg import consultar_rest, ErrorREST, validar_metadatos, repositorio_autorizado

TemaSoporte = Literal["red_windows", "openvino_genai", "red_y_openvino"]
TEMAS = ("red_windows", "openvino_genai", "red_y_openvino")
CRITERIOS_CONSULTA = {"CONSULTA_COINCIDE_MODELO", "CONSULTA_EXPLICITA_RECTIFICA_MODELO"}
MCP_NOMBRE = "consultar_documentacion_mcp"
REST_NOMBRE = "consultar_repositorio_openvino"


class EntradaMCP(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    tema: Literal["red_windows"]


class EntradaREST(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")
    repositorio: Literal["openvino_genai"]


def plan_externo(estado, habilitado: bool, comentario: str | None) -> tuple[str, ...]:
    """Lista blanca: solo consulta explícita, tema congruente y autorización del operador."""
    if not habilitado or not isinstance(comentario, str):
        return ()
    if (estado.get("estado") != "CONSULTA_TECNICA_PENDIENTE"
            or estado.get("categoria") != "CONSULTA_TECNICA"
            or estado.get("estado_clasificacion") not in {"VALIDA", "VALIDA_REGLA_CONSULTA"}
            or estado.get("criterio_intencion") not in CRITERIOS_CONSULTA
            or estado.get("elegible_alta") is not False
            or estado.get("decision_humana") != "NO_APLICA"
            or estado.get("error_operacion") is not None):
        return ()
    from src.clasificacion import guardrail_previo
    if guardrail_previo(comentario):
        return ()
    tema = estado.get("tema_soporte")
    t = normalizar(comentario)
    red = bool(re.search(r"\bred\b", t) and re.search(r"\bwindows\b", t))
    repo = bool(re.search(r"\bopenvino\b", t) and re.search(r"\brepositorio\b", t))
    if tema == "red_windows" and red:
        return (MCP_NOMBRE,)
    if tema == "openvino_genai" and repo:
        return (REST_NOMBRE,)
    if tema == "red_y_openvino" and red and repo:
        return (MCP_NOMBRE, REST_NOMBRE)
    return ()


def _enlaces_validos(enlaces):
    if not isinstance(enlaces, list) or not 1 <= len(enlaces) <= 5:
        return False
    for url in enlaces:
        if not isinstance(url, str) or len(url) > 400 or any(c.isspace() for c in url):
            return False
        try:
            p = urlsplit(url)
            if p.scheme != "https" or p.netloc != "learn.microsoft.com" or not p.path or p.query or p.fragment:
                return False
        except ValueError:
            return False
    return True


def resumen_mcp(r):
    """Conserva referencias acotadas, nunca el cuerpo de respuesta ni texto libre."""
    if not isinstance(r, dict):
        return {"estado": "RESPUESTA_MCP_INVALIDA"}
    if r.get("estado") == "MCP_RESPUESTA_SIN_ENLACES":
        return {"estado": "MCP_RESPUESTA_SIN_ENLACES"}
    version = r.get("version_protocolo")
    if (r.get("estado") != "MCP_CONSULTA_OK" or r.get("conexion_mcp") is not True
            or r.get("herramienta_llamada") != "microsoft_docs_search"
            or r.get("tema") != "red_windows" or not isinstance(version, str)
            or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", version)
            or not _enlaces_validos(r.get("referencias"))):
        return {"estado": "RESPUESTA_MCP_INVALIDA"}
    return {"estado": "MCP_CONSULTA_OK", "conexion_mcp": True,
            "version_protocolo": version, "herramienta_remota": "microsoft_docs_search",
            "referencias": list(r["referencias"])}


def resumen_rest(r):
    if (not isinstance(r, dict) or r.get("estado") != "REST_CONSULTA_OK"
            or r.get("conexion_rest") is not True or r.get("codigo_http") != 200
            or r.get("metodo_http") != "GET" or r.get("herramienta_llamada") != REST_NOMBRE
            or r.get("repositorio_autorizado") != "openvino_genai"):
        return {"estado": "RESPUESTA_REST_INVALIDA"}
    try:
        m = validar_metadatos(r.get("metadatos"), repositorio_autorizado("openvino_genai"))
    except ErrorREST:
        return {"estado": "RESPUESTA_REST_INVALIDA"}
    return {"estado": "REST_CONSULTA_OK", "conexion_rest": True, "codigo_http": 200,
            "metodo_http": "GET", "metadatos": m}


ERRORES_MCP = {"TEMA_NO_AUTORIZADO", "ESQUEMA_MCP_INCOMPATIBLE", "CATALOGO_MCP_INCOMPATIBLE",
               "HERRAMIENTA_MCP_NO_DISPONIBLE", "ERROR_HERRAMIENTA_MCP"}
ERRORES_REST = {"REPOSITORIO_NO_AUTORIZADO", "LIMITE_API_REST", "ACCESO_REST_DENEGADO",
                "REPOSITORIO_NO_ENCONTRADO", "REDIRECCION_REST_NO_PERMITIDA",
                "SERVICIO_REST_NO_DISPONIBLE", "ERROR_HTTP_REST",
                "RESPUESTA_REST_INCOMPATIBLE", "RESPUESTA_REST_NO_JSON",
                "RESPUESTA_REST_EXCEDE_LIMITE", "TIEMPO_AGOTADO_REST", "ERROR_CONEXION_REST"}


def ejecutar_mcp(tema):
    if tema != "red_windows":
        return {"estado": "TEMA_NO_AUTORIZADO"}
    try:
        return resumen_mcp(asyncio.run(consultar_mcp(tema)))
    except TimeoutError:
        return {"estado": "TIEMPO_AGOTADO_MCP"}
    except ErrorMCP as e:
        return {"estado": e.codigo if e.codigo in ERRORES_MCP else "ERROR_CONEXION_MCP"}
    except Exception:
        return {"estado": "ERROR_CONEXION_MCP"}


def ejecutar_rest(repositorio):
    if repositorio != "openvino_genai":
        return {"estado": "REPOSITORIO_NO_AUTORIZADO"}
    try:
        return resumen_rest(asyncio.run(consultar_rest(repositorio)))
    except ErrorREST as e:
        return {"estado": e.codigo if e.codigo in ERRORES_REST else "ERROR_CONEXION_REST",
                "codigo_http": e.codigo_http if type(e.codigo_http) is int else None}
    except Exception:
        return {"estado": "ERROR_CONEXION_REST"}


def construir_herramientas_externas():
    from langchain_core.tools import tool

    @tool(args_schema=EntradaMCP)
    def consultar_documentacion_mcp(tema: str) -> dict:
        """Busca referencias públicas de configuración de red en Windows mediante MCP."""
        return ejecutar_mcp(tema)

    @tool(args_schema=EntradaREST)
    def consultar_repositorio_openvino(repositorio: str) -> dict:
        """Lee metadatos públicos del repositorio oficial OpenVINO GenAI mediante REST."""
        return ejecutar_rest(repositorio)

    return consultar_documentacion_mcp, consultar_repositorio_openvino


def concluir_servicios(plan, mcp, rest):
    exitos = sum((nombre == MCP_NOMBRE and (mcp or {}).get("estado") == "MCP_CONSULTA_OK")
                 or (nombre == REST_NOMBRE and (rest or {}).get("estado") == "REST_CONSULTA_OK")
                 for nombre in plan)
    if plan and exitos == len(plan):
        return {"estado": "CONSULTA_TECNICA_REFERENCIAS",
                "estado_servicios_externos": "COMPLETADO",
                "motivos": ["REFERENCIAS_PUBLICAS_DISPONIBLES_NO_RESUELVE_INCIDENTE"]}
    return {"estado": "CONSULTA_TECNICA_PENDIENTE",
            "estado_servicios_externos": "PARCIAL" if exitos else "ERROR",
            "motivos": ["SERVICIO_EXTERNO_INCOMPLETO_DERIVAR_SOPORTE"]}
