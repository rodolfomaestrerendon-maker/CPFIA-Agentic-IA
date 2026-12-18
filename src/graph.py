"""Grafo con validación y herramientas secuenciales de solo lectura."""
import os
from pathlib import Path
from typing import Callable

os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"
os.environ["LANGGRAPH_STRICT_MSGPACK"] = "true"

from langgraph.graph import START, END, StateGraph
from langgraph.runtime import Runtime
from langgraph.types import interrupt
from src.hitl import construir_interrupcion, aplicar_decision, solicitud_aprobable
from src.memoria_operativa import registrar_evento
from src.clasificacion import ALTA_DEMO, CATEGORIAS, Clasificacion, guardrail_previo
from src.decision_intencion import resolver_intencion
from src.inventario import DB_PATH
from src.politicas import evaluar_requisitos_basicos
from src.state import EstadoIECG
from src.tools import construir_herramientas
from src.servicios_externos import (construir_herramientas_externas, plan_externo, MCP_NOMBRE, REST_NOMBRE)

from src.resiliencia_servicios import verificar_invocacion, invocar_con_auditoria, finalizar_con_auditoria

def validar_requisitos(estado: EstadoIECG) -> dict:
    return {"motivos": evaluar_requisitos_basicos(estado), "elegible_alta": False}

def construir_grafo(
    ruta_bd: Path = DB_PATH,
    clasificador: Callable[[str], Clasificacion] | None = None,
    comentario_sintetico: str | None = None,
    checkpointer=None,
    store=None,
    habilitar_hitl=False,
    habilitar_servicios_externos=False,
):
    inventario_tool, politicas_tool, normativa_tool = construir_herramientas(ruta_bd)
    mcp_tool, rest_tool = construir_herramientas_externas()

    def orquestar_intencion(estado: EstadoIECG):
        # El comentario permanece fuera del estado y de los JSON de evidencias.
        texto = ALTA_DEMO if comentario_sintetico is None else comentario_sintetico
        bloqueo = guardrail_previo(texto)
        if bloqueo == "COMENTARIO_VACIO":
            return {"categoria": "AMBIGUO", "estado_clasificacion": "ENTRADA_VACIA", "motivos": [bloqueo]}
        if bloqueo:
            return {"categoria": "FUERA_DE_ALCANCE", "estado_clasificacion": "BLOQUEADA_GUARDRAIL",
                    "motivos": [bloqueo]}
        if clasificador is None:
            if comentario_sintetico is not None:
                return {"categoria": "AMBIGUO", "estado_clasificacion": "SIN_CLASIFICADOR",
                        "motivos": ["TEXTO_LIBRE_REQUIERE_CLASIFICACION"]}
            return {"categoria": "ALTA_Y_ACTIVACION", "estado_clasificacion": "OMITIDA_MODO_ESTRUCTURADO"}
        try:
            r = clasificador(texto)
            if not isinstance(r, Clasificacion) or r.categoria not in CATEGORIAS:
                raise ValueError("Resultado inválido")
        except Exception:
            r = Clasificacion("AMBIGUO", "ERROR_MODELO")
        decision = resolver_intencion(texto, r)
        return {
            "categoria": decision.categoria,
            "estado_clasificacion": decision.estado,
            "modelo_intencion": r.modelo,
            "latencia_modelo_s": r.latencia_s,
            "categoria_modelo": r.categoria if r.estado == "VALIDA" else None,
            "estado_salida_modelo": r.estado if r.estado in {"VALIDA", "FORMATO_INVALIDO", "ERROR_MODELO"} else "ERROR_MODELO",
            "criterio_intencion": decision.criterio,
        }

    def ruta_intencion(s):
        if s["estado_clasificacion"] == "BLOQUEADA_GUARDRAIL":
            return "guardrail"
        if s["categoria"] == "ALTA_Y_ACTIVACION":
            if s.get("tema_soporte") is not None:
                return "revision"
            # Defensa adicional: el modo de referencia estructurado sigue separado.
            if s["estado_clasificacion"] == "OMITIDA_MODO_ESTRUCTURADO":
                return "alta"
            if (s["estado_clasificacion"] == "VALIDA"
                    and s.get("criterio_intencion") == "ALTA_EXPLICITA_COINCIDE_MODELO"):
                return "alta"
            return "revision"
        return {
            "CONSULTA_TECNICA": "tecnica",
            "FUERA_DE_ALCANCE": "fuera",
        }.get(s["categoria"], "revision")

    def bloquear_guardrail(s):
        return {"estado": "BLOQUEADA_GUARDRAIL", "elegible_alta": False, "elegible_tecnica": False}

    def fuera_de_alcance(s):
        return {"estado": "FUERA_DE_ALCANCE", "motivos": ["SOLICITUD_FUERA_DE_ALCANCE"],
                "elegible_alta": False, "elegible_tecnica": False}

    def revision_manual(s):
        motivo = "TEMA_SOPORTE_INCOMPATIBLE_CON_ALTA" if s.get("tema_soporte") and s.get("categoria") == "ALTA_Y_ACTIVACION" else "INTENCION_NO_CONFIRMADA_" + s["estado_clasificacion"]
        return {"estado": "REVISION_MANUAL",
                "motivos": s["motivos"] or [motivo],
                "elegible_alta": False, "elegible_tecnica": False}

    def consulta_tecnica(s):
        cambios = {"estado": "CONSULTA_TECNICA_PENDIENTE",
                   "motivos": ["DERIVAR_A_SOPORTE_ADMINISTRATIVO"],
                   "elegible_alta": False, "elegible_tecnica": False}
        plan = plan_externo({**s, **cambios}, habilitar_servicios_externos, comentario_sintetico)
        cambios["plan_servicios_externos"] = list(plan)
        cambios["estado_servicios_externos"] = (
            "PENDIENTE" if plan else ("NO_AUTORIZADO_O_TEMA_NO_CORROBORADO" if s.get("tema_soporte") else "NO_APLICA")
        )
        return cambios

    def ruta_soporte(s):
        plan = s.get("plan_servicios_externos", [])
        if MCP_NOMBRE in plan:
            return "mcp"
        if REST_NOMBRE in plan:
            return "rest"
        return "fin"

    def ejecutar_externa(s, herramienta, args, campo, error):
        plan = plan_externo(s, habilitar_servicios_externos, comentario_sintetico)
        permitida = verificar_invocacion(plan, s.get("plan_servicios_externos", []),
                                         s.get("herramientas_llamadas", []), herramienta.name)
        cambios, registro = invocar_con_auditoria(herramienta, args, campo, error, autorizada=permitida)
        cambios["auditoria_servicios"] = [*s.get("auditoria_servicios", []), registro]
        cambios["herramientas_llamadas"] = [*s.get("herramientas_llamadas", [])]
        if registro["invocaciones"]:
            cambios["herramientas_llamadas"].append(herramienta.name)
        return cambios

    def consultar_documentacion_mcp(s):
        return ejecutar_externa(s, mcp_tool, {"tema": "red_windows"}, "resultado_mcp", "ERROR_CONEXION_MCP")

    def consultar_repositorio_rest(s):
        return ejecutar_externa(s, rest_tool, {"repositorio": "openvino_genai"}, "resultado_rest", "ERROR_CONEXION_REST")

    def finalizar_consulta_externa(s):
        return {**finalizar_con_auditoria(s.get("plan_servicios_externos", []), s.get("herramientas_llamadas", []),
                                             s.get("auditoria_servicios", []), s.get("resultado_mcp"), s.get("resultado_rest")),
                "elegible_alta": False, "elegible_tecnica": False}

    def ejecutar_herramienta(estado, herramienta, args, campo=None):
        llamadas = [*estado["herramientas_llamadas"], herramienta.name]
        try:
            valor = herramienta.invoke(args)
            cambios = {campo: valor} if campo else valor
            return {**cambios, "herramientas_llamadas": llamadas}
        except Exception:
            return {
                "herramientas_llamadas": llamadas,
                "error_operacion": "FALLO_" + herramienta.name.upper(),
                "elegible_tecnica": False, "elegible_alta": False,
            }

    def consultar_inventario(estado: EstadoIECG):
        return ejecutar_herramienta(
            estado, inventario_tool, {"id_dispositivo": estado["id_dispositivo"]}, "inventario"
        )

    def consultar_politicas(estado: EstadoIECG):
        return ejecutar_herramienta(estado, politicas_tool, {}, "politicas")

    def evaluar_normativa(estado: EstadoIECG):
        claves = ("id_dispositivo", "numero_usuarios", "red_configurada",
                  "clave_cumple_minimo", "inventario", "politicas")
        return ejecutar_herramienta(estado, normativa_tool, {k: estado[k] for k in claves})

    def bloquear_requisitos(estado: EstadoIECG):
        return {"estado": "BLOQUEADA_REQUISITOS", "elegible_alta": False}

    def bloquear_error(estado: EstadoIECG):
        return {"estado": "BLOQUEADA_ERROR_DATOS", "motivos": [estado["error_operacion"] or "ERROR_DATOS"],
                "elegible_tecnica": False, "elegible_alta": False}

    def rechazar_normativa(estado: EstadoIECG):
        return {"estado": "RECHAZADA_NORMATIVA", "elegible_tecnica": False, "elegible_alta": False}

    def pendiente_aprobacion(estado: EstadoIECG):
        return {"estado": "PENDIENTE_APROBACION", "elegible_alta": False,
                "motivos": ["REQUIERE_APROBACION_HUMANA"],
                "decision_humana": "PENDIENTE" if habilitar_hitl else "NO_APLICA",
                "aprobacion_simulada": False}

    def solicitar_aprobacion(estado: EstadoIECG):
        if not solicitud_aprobable(estado):
            return aplicar_decision(estado, None)
        # No ejecutar escrituras ni llamar al modelo antes de interrupt().
        # Al reanudar, LangGraph vuelve a comenzar este nodo, no el grafo entero.
        decision = interrupt(construir_interrupcion(estado))
        return aplicar_decision(estado, decision)

    def registrar_memoria_largo_plazo(estado: EstadoIECG, runtime: Runtime):
        # El contexto histórico se añade para auditoría, nunca cambia la elegibilidad.
        try:
            return registrar_evento(runtime.store, estado)
        except Exception:
            return {"memoria_largo_plazo_estado": "ERROR_STORE",
                    "memorias_previas": [], "memorias_previas_recuperadas": 0}

    g = StateGraph(EstadoIECG)
    for nodo in (validar_requisitos, orquestar_intencion, bloquear_guardrail, fuera_de_alcance,
                 revision_manual, consulta_tecnica, consultar_inventario, consultar_politicas,
                 evaluar_normativa, bloquear_requisitos, bloquear_error, rechazar_normativa, pendiente_aprobacion,
                 consultar_documentacion_mcp, consultar_repositorio_rest, finalizar_consulta_externa,
                 registrar_memoria_largo_plazo):
        g.add_node(nodo.__name__, nodo)
    g.add_edge(START, "validar_requisitos")
    g.add_conditional_edges(
        "validar_requisitos",
        lambda s: "bloquear" if s["motivos"] else "consultar",
        {"bloquear": "bloquear_requisitos", "consultar": "orquestar_intencion"},
    )
    g.add_conditional_edges("orquestar_intencion", ruta_intencion, {
        "alta": "consultar_inventario", "guardrail": "bloquear_guardrail",
        "tecnica": "consulta_tecnica", "fuera": "fuera_de_alcance", "revision": "revision_manual"
    })
    g.add_conditional_edges(
        "consultar_inventario", lambda s: "error" if s["error_operacion"] else "ok",
        {"error": "bloquear_error", "ok": "consultar_politicas"},
    )
    g.add_conditional_edges(
        "consultar_politicas", lambda s: "error" if s["error_operacion"] else "ok",
        {"error": "bloquear_error", "ok": "evaluar_normativa"},
    )
    def ruta_dictamen(s):
        if s["error_operacion"]:
            return "error"
        return "pendiente" if s["elegible_tecnica"] else "rechazo"

    g.add_conditional_edges("evaluar_normativa", ruta_dictamen, {
        "error": "bloquear_error", "pendiente": "pendiente_aprobacion", "rechazo": "rechazar_normativa"
    })
    for final in ("bloquear_requisitos", "bloquear_error", "rechazar_normativa",
                  "bloquear_guardrail", "fuera_de_alcance", "revision_manual"):
        g.add_edge(final, END)
    if habilitar_hitl:
        if checkpointer is None:
            raise ValueError("HITL requiere checkpointer")
        g.add_node("solicitar_aprobacion", solicitar_aprobacion)
        g.add_edge("pendiente_aprobacion", "solicitar_aprobacion")
        g.add_conditional_edges(
            "solicitar_aprobacion",
            lambda s: "registrar" if s["estado"] in {"APROBADA_SIMULACION", "RECHAZADA_SIMULACION"} else "fin",
            {"registrar": "registrar_memoria_largo_plazo", "fin": END},
        )
    else:
        # Solo para las pruebas de regresión de las etapas anteriores; no aprueba nada.
        g.add_edge("pendiente_aprobacion", "registrar_memoria_largo_plazo")
    g.add_conditional_edges("consulta_tecnica", ruta_soporte, {
        "mcp": "consultar_documentacion_mcp", "rest": "consultar_repositorio_rest", "fin": "registrar_memoria_largo_plazo"
    })
    g.add_conditional_edges("consultar_documentacion_mcp",
                            lambda s: "rest" if REST_NOMBRE in s.get("plan_servicios_externos", []) else "fin",
                            {"rest": "consultar_repositorio_rest", "fin": "finalizar_consulta_externa"})
    g.add_edge("consultar_repositorio_rest", "finalizar_consulta_externa")
    g.add_edge("finalizar_consulta_externa", "registrar_memoria_largo_plazo")
    g.add_edge("registrar_memoria_largo_plazo", END)
    return g.compile(checkpointer=checkpointer, store=store)
