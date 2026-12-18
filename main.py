"""Ejecuta la etapa 3.6.5 con archivos JSON sintéticos; nunca aprovisiona equipos."""
import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

from pydantic import ValidationError
from src.memoria import abrir_memoria
from src.hitl import iniciar_hilo_hitl
from src.graph import construir_grafo
from src.store_langgraph import StoreSQLiteLocal
from src.schemas import SolicitudEntrada
from src.orquestador import OrquestadorLocal
from src.state import crear_estado

ROOT = Path(__file__).resolve().parent

def registrar(resultado: dict) -> None:
    carpeta = ROOT / "docs" / "evidencias"
    carpeta.mkdir(parents=True, exist_ok=True)
    archivo = carpeta / f"resiliencia_inicio_{resultado['solicitud_id']}.json"
    archivo.write_text(json.dumps(resultado, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(resultado, indent=2, ensure_ascii=False))
    print(f"Evidencia local: {archivo.relative_to(ROOT)}")

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--solicitud", type=Path, default=ROOT / "data" / "solicitud_demo.json")
    parser.add_argument("--sin-ia", action="store_true", help="Modo de referencia estructurado sin LLM")
    parser.add_argument("--servicios-externos", action="store_true", help="Autoriza consultas públicas predefinidas de solo lectura")
    args = parser.parse_args()
    solicitud_id = uuid4().hex
    base = {
        "solicitud_id": solicitud_id,
        "fecha_utc": datetime.now(timezone.utc).isoformat(),
        "modo": "SIMULACION_ADMINISTRATIVA",
        "etapa": "3.6.5",
        "modo_inferencia": "ESTRUCTURADO_SIN_IA" if args.sin_ia else "QWEN_LOCAL",
        "elegible_tecnica": False,
        "elegible_alta": False,
        "thread_id": None,
        "memoria_persistida": False,
    }
    try:
        if args.solicitud.stat().st_size > 65536:
            raise ValueError("Archivo superior al límite del piloto")
        solicitud = SolicitudEntrada.model_validate_json(args.solicitud.read_bytes())
    except ValidationError as exc:
        # No registrar valores, mensajes ni nombres de campos desconocidos.
        errores = sorted({error["type"] for error in exc.errors(include_input=False)})
        registrar({**base, "estado": "ENTRADA_INVALIDA", "motivos": errores})
        return 2
    except (OSError, ValueError):
        registrar({**base, "estado": "ENTRADA_INVALIDA", "motivos": ["ARCHIVO_NO_LEGIBLE_O_EXCESIVO"]})
        return 2

    # El comentario libre permanece fuera del estado y del checkpointer.
    # Se asigna un hilo distinto por solicitud aceptada.
    base["thread_id"] = solicitud_id
    try:
        with abrir_memoria() as memoria:
            grafo = construir_grafo(
                clasificador=None if args.sin_ia else OrquestadorLocal(),
                comentario_sintetico=solicitud.comentario_sintetico,
                checkpointer=memoria,
                store=StoreSQLiteLocal(),
                habilitar_hitl=True,
                habilitar_servicios_externos=args.servicios_externos,
            )
            arquitectura = ROOT / "docs" / "arquitectura"
            arquitectura.mkdir(parents=True, exist_ok=True)
            (arquitectura / "grafo_etapa3_6_5.mmd").write_text(
                grafo.get_graph().draw_mermaid(), encoding="utf-8"
            )
            resultado, metadatos = iniciar_hilo_hitl(
                grafo, memoria, crear_estado(solicitud, solicitud_id), solicitud_id
            )
        registrar({**base, **resultado, **metadatos,
                   "archivo_memoria": "data/memoria_agent.sqlite3",
                   "archivo_store": "data/store_operativo.sqlite3"})
    except Exception:
        # Ante un fallo inesperado, no registrar el texto de la excepción ni autorizar.
        registrar({**base, "estado": "ERROR_EJECUCION", "motivos": ["FALLO_INTERNO"]})
        return 1
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
