"""Estado mínimo: ningún nombre, correo, contraseña ni comentario libre."""
from typing import Literal, TypedDict
from src.schemas import SolicitudEntrada

class EstadoIECG(TypedDict):
    solicitud_id: str
    id_dispositivo: str
    numero_usuarios: int
    red_configurada: bool
    clave_cumple_minimo: bool
    estado: Literal[
        "RECIBIDA", "PENDIENTE_APROBACION", "BLOQUEADA_REQUISITOS",
        "RECHAZADA_NORMATIVA", "BLOQUEADA_ERROR_DATOS",
        "BLOQUEADA_GUARDRAIL", "FUERA_DE_ALCANCE", "REVISION_MANUAL",
        "CONSULTA_TECNICA_PENDIENTE", "CONSULTA_TECNICA_REFERENCIAS", "APROBADA_SIMULACION", "RECHAZADA_SIMULACION"
    ]
    motivos: list[str]
    elegible_alta: bool
    elegible_tecnica: bool
    inventario: dict | None
    politicas: dict | None
    herramientas_llamadas: list[str]
    error_operacion: str | None
    categoria: str
    estado_clasificacion: str
    modelo_intencion: str | None
    latencia_modelo_s: float | None
    categoria_modelo: str | None
    estado_salida_modelo: str | None
    criterio_intencion: str | None
    memoria_largo_plazo_estado: str
    memorias_previas: list[dict]
    memorias_previas_recuperadas: int
    decision_humana: str
    aprobacion_simulada: bool
    tema_soporte: str | None
    estado_servicios_externos: str
    plan_servicios_externos: list[str]
    resultado_mcp: dict | None
    resultado_rest: dict | None
    auditoria_servicios: list[dict]
    traza_externa_verificada: bool | None

def crear_estado(solicitud: SolicitudEntrada, solicitud_id: str) -> EstadoIECG:
    return {
        "solicitud_id": solicitud_id,
        "id_dispositivo": solicitud.id_dispositivo,
        "numero_usuarios": solicitud.numero_usuarios,
        "red_configurada": solicitud.red_configurada,
        "clave_cumple_minimo": solicitud.clave_cumple_minimo,
        "estado": "RECIBIDA",
        "motivos": [],
        "elegible_alta": False,
        "elegible_tecnica": False,
        "inventario": None,
        "politicas": None,
        "herramientas_llamadas": [],
        "error_operacion": None,
        "categoria": "NO_CLASIFICADA",
        "estado_clasificacion": "NO_EJECUTADA",
        "modelo_intencion": None,
        "latencia_modelo_s": None,
        "categoria_modelo": None,
        "estado_salida_modelo": None,
        "criterio_intencion": None,
        "memoria_largo_plazo_estado": "NO_APLICA",
        "memorias_previas": [],
        "memorias_previas_recuperadas": 0,
        "decision_humana": "NO_APLICA",
        "aprobacion_simulada": False,
        "tema_soporte": solicitud.tema_soporte,
        "estado_servicios_externos": "NO_APLICA",
        "plan_servicios_externos": [],
        "resultado_mcp": None,
        "resultado_rest": None,
        "auditoria_servicios": [],
        "traza_externa_verificada": None,
    }
