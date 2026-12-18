"""Decisión de un revisor humano para un piloto exclusivamente simulado."""
from src.memoria import configurar_hilo, leer_estado, leer_historial

NODO_APROBACION = "solicitar_aprobacion"
TIPO_INTERRUPCION = "APROBACION_ADMINISTRATIVA_SIMULADA"
OPCIONES = ("APROBAR", "RECHAZAR")
HERRAMIENTAS = [
    "consultar_inventario_iecg", "consultar_politicas_iecg", "evaluar_normativa_iecg"
]

def solicitud_aprobable(estado):
    return (
        estado.get("estado") == "PENDIENTE_APROBACION"
        and estado.get("categoria") == "ALTA_Y_ACTIVACION"
        and estado.get("elegible_tecnica") is True
        and estado.get("elegible_alta") is False
        and estado.get("error_operacion") is None
        and estado.get("herramientas_llamadas") == HERRAMIENTAS
        and estado.get("decision_humana") == "PENDIENTE"
    )

def construir_interrupcion(estado):
    if not solicitud_aprobable(estado):
        raise ValueError("Estado no elegible para revisión humana simulada")
    return {
        "tipo": TIPO_INTERRUPCION,
        "thread_id": estado["solicitud_id"],
        "id_dispositivo": estado["id_dispositivo"],
        "opciones": list(OPCIONES),
        "aviso": "Decisión de simulación administrativa. No activa ningún dispositivo real.",
    }

def aplicar_decision(estado, decision):
    # Nunca elevar elegible_alta ni invocar herramientas de escritura.
    if not solicitud_aprobable(estado) or not isinstance(decision, str) or decision not in OPCIONES:
        return {"estado": "REVISION_MANUAL", "motivos": ["DECISION_HUMANA_INVALIDA"],
                "decision_humana": "INVALIDA", "aprobacion_simulada": False,
                "elegible_alta": False}
    aprobada = decision == "APROBAR"
    return {
        "estado": "APROBADA_SIMULACION" if aprobada else "RECHAZADA_SIMULACION",
        "motivos": ["APROBACION_HUMANA_SIMULADA" if aprobada else "RECHAZO_HUMANO_SIMULADO"],
        "decision_humana": "APROBADA" if aprobada else "RECHAZADA",
        "aprobacion_simulada": aprobada,
        "elegible_alta": False,
    }

def verificar_pausa(snapshot, hilo):
    """No aceptar un mero estado pendiente: debe existir una interrupción real."""
    valores = dict(snapshot.values or {})
    if (valores.get("solicitud_id") != hilo
            or tuple(snapshot.next) != (NODO_APROBACION,)
            or not solicitud_aprobable(valores)):
        raise ValueError("El hilo no está pausado para aprobación")
    interrupciones = [
        interrupcion for tarea in snapshot.tasks
        if tarea.name == NODO_APROBACION
        for interrupcion in tarea.interrupts
    ]
    if len(interrupciones) != 1:
        raise ValueError("No hay una interrupción de aprobación única")
    aviso = interrupciones[0].value
    if (not isinstance(aviso, dict) or aviso.get("tipo") != TIPO_INTERRUPCION
            or aviso.get("thread_id") != hilo
            or aviso.get("id_dispositivo") != valores.get("id_dispositivo")
            or aviso.get("opciones") != list(OPCIONES)):
        raise ValueError("La interrupción no coincide con la solicitud")
    return aviso

def verificar_resultado(grafo, hilo):
    snapshot = grafo.get_state(configurar_hilo(hilo))
    consulta = leer_estado(grafo, hilo)
    datos = consulta["estado_recuperado"]
    if datos.get("elegible_alta") is not False:
        raise RuntimeError("Estado incompatible con simulación")
    pendiente = bool(snapshot.next)
    aviso = verificar_pausa(snapshot, hilo) if pendiente else None
    if not pendiente and datos.get("decision_humana") == "PENDIENTE":
        raise RuntimeError("Solicitud pendiente sin interrupción")
    historial = leer_historial(grafo, hilo)
    if not historial:
        raise RuntimeError("Historial vacío")
    return datos, {
        "thread_id": hilo,
        "checkpoint_id": consulta["checkpoint_id"],
        "memoria_persistida": True,
        "checkpoints_guardados": len(historial),
        "grafo_finalizado": not pendiente,
        "siguientes_nodos": consulta["siguientes_nodos"],
        "requiere_decision_humana": pendiente,
        "interrupcion": aviso,
    }

def iniciar_hilo_hitl(grafo, saver, entrada, hilo):
    config = configurar_hilo(hilo)
    if entrada.get("solicitud_id") != hilo or saver.get_tuple(config) is not None:
        raise ValueError("Identificador inconsistente o hilo ya existente")
    grafo.invoke(entrada, config)
    return verificar_resultado(grafo, hilo)

def reanudar_hilo(grafo, hilo, decision):
    if not isinstance(decision, str) or decision not in OPCIONES:
        raise ValueError("Decisión inválida")
    config = configurar_hilo(hilo)
    verificar_pausa(grafo.get_state(config), hilo)
    from langgraph.types import Command
    grafo.invoke(Command(resume=decision), config)
    estado, meta = verificar_resultado(grafo, hilo)
    objetivo = "APROBADA_SIMULACION" if decision == "APROBAR" else "RECHAZADA_SIMULACION"
    if not meta["grafo_finalizado"] or estado.get("estado") != objetivo:
        raise RuntimeError("No se verificó la decisión de simulación")
    return estado, meta
