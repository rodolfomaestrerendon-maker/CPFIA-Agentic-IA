"""Persistencia de estado por solicitud, para un piloto local con datos sintéticos."""
from contextlib import contextmanager
import os
from pathlib import Path
import re

# El serializador debe admitir únicamente los tipos necesarios del estado.
os.environ["LANGGRAPH_STRICT_MSGPACK"] = "true"
os.environ["LANGSMITH_TRACING"] = "false"
os.environ["LANGCHAIN_TRACING_V2"] = "false"

ROOT = Path(__file__).resolve().parents[1]
MEMORIA_PATH = ROOT / "data" / "memoria_agent.sqlite3"

def configurar_hilo(thread_id: str) -> dict:
    """Identificador opaco, generado por la aplicación; nunca un dato personal."""
    if not isinstance(thread_id, str) or not re.fullmatch(r"[0-9a-f]{32}", thread_id):
        raise ValueError("Identificador de hilo inválido")
    return {"configurable": {"thread_id": thread_id}}

@contextmanager
def abrir_memoria(ruta: Path = MEMORIA_PATH, *, existente: bool = False):
    """Mantiene abierta la conexión durante el uso del grafo y la cierra al terminar."""
    ruta = Path(ruta)
    if existente and not ruta.is_file():
        raise FileNotFoundError("No existe la base de memoria")
    ruta.parent.mkdir(parents=True, exist_ok=True)
    from langgraph.checkpoint.sqlite import SqliteSaver
    with SqliteSaver.from_conn_string(str(ruta)) as saver:
        yield saver

def id_checkpoint(snapshot) -> str | None:
    return snapshot.config.get("configurable", {}).get("checkpoint_id")

def leer_estado(grafo, thread_id: str) -> dict:
    """Recupera el último estado sin ejecutar nodos del grafo."""
    config = configurar_hilo(thread_id)
    snapshot = grafo.get_state(config)
    valores = dict(snapshot.values or {})
    if valores.get("solicitud_id") != thread_id:
        raise LookupError("Hilo no encontrado")
    checkpoint_id = id_checkpoint(snapshot)
    if not checkpoint_id:
        raise LookupError("Checkpoint no encontrado")
    # El estado del grafo solo contiene metadatos sintéticos, no el comentario.
    return {
        "thread_id": thread_id,
        "checkpoint_id": checkpoint_id,
        "grafo_finalizado": not bool(snapshot.next),
        "siguientes_nodos": list(snapshot.next),
        "estado_recuperado": valores,
    }

def leer_historial(grafo, thread_id: str) -> list[dict]:
    """Resumen cronológico (no reejecuta nodos ni expone la salida cruda del LLM)."""
    # Confirma que el hilo existe antes de consultar sus checkpoints.
    leer_estado(grafo, thread_id)
    snapshots = list(grafo.get_state_history(configurar_hilo(thread_id)))
    historial = []
    for snapshot in reversed(snapshots):
        valores = snapshot.values or {}
        historial.append({
            "checkpoint_id": id_checkpoint(snapshot),
            "paso": (snapshot.metadata or {}).get("step"),
            "estado": valores.get("estado"),
            "categoria": valores.get("categoria"),
            "herramientas_llamadas": valores.get("herramientas_llamadas", []),
            "siguientes_nodos": list(snapshot.next),
        })
    return historial

def ejecutar_nuevo_hilo(grafo, saver, entrada: dict, thread_id: str) -> tuple[dict, dict]:
    """Crea un hilo nuevo y verifica que el estado final quedó guardado."""
    config = configurar_hilo(thread_id)
    if entrada.get("solicitud_id") != thread_id:
        raise ValueError("Identificador de solicitud no coincide")
    # Nunca mezclar solicitudes ni reiniciar una ejecución existente.
    if saver.get_tuple(config) is not None:
        raise ValueError("Hilo ya existente")
    resultado = grafo.invoke(entrada, config)
    recuperado = leer_estado(grafo, thread_id)
    if not recuperado["grafo_finalizado"] or recuperado["estado_recuperado"] != resultado:
        raise RuntimeError("No se verificó el estado final en memoria")
    historial = leer_historial(grafo, thread_id)
    if not historial:
        raise RuntimeError("Historial vacío")
    metadata = {
        "thread_id": thread_id,
        "checkpoint_id": recuperado["checkpoint_id"],
        "memoria_persistida": True,
        "checkpoints_guardados": len(historial),
        "grafo_finalizado": True,
    }
    return resultado, metadata
