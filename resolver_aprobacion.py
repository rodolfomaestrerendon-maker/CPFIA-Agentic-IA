"""Registra una decisión humana explícita de simulación y reanuda su hilo."""
import argparse
from datetime import datetime, timezone
import json
from pathlib import Path
from src.memoria import abrir_memoria, configurar_hilo
from src.graph import construir_grafo
from src.hitl import reanudar_hilo
from src.store_langgraph import StoreSQLiteLocal

ROOT = Path(__file__).resolve().parent

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--hilo", required=True, help="thread_id de una solicitud pausada en etapa 3.5")
    p.add_argument("--decision", required=True, choices=("aprobar", "rechazar"))
    args = p.parse_args()
    try:
        configurar_hilo(args.hilo)
        with abrir_memoria(existente=True) as memoria:
            # No se carga el modelo; la única ruta admisible es el interrupt pendiente.
            grafo = construir_grafo(checkpointer=memoria, store=StoreSQLiteLocal(),
                                     habilitar_hitl=True)
            estado, meta = reanudar_hilo(grafo, args.hilo, args.decision.upper())
        resultado = {
            "etapa": "3.5", "modo": "REANUDACION_HUMANA_SIMULADA_SIN_INFERENCIA",
            "fecha_decision_utc": datetime.now(timezone.utc).isoformat(),
            **estado, **meta,
        }
        carpeta = ROOT / "docs" / "evidencias"
        carpeta.mkdir(parents=True, exist_ok=True)
        archivo = carpeta / f"hitl_decision_{args.hilo}.json"
        archivo.write_text(json.dumps(resultado, ensure_ascii=False, indent=2), encoding="utf-8")
        print(json.dumps(resultado, ensure_ascii=False, indent=2))
        print(f"Evidencia local: {archivo.relative_to(ROOT)}")
        return 0
    except (ValueError, LookupError, FileNotFoundError):
        print("DECISION_NO_APLICADA: verifica el hilo y que tenga una interrupción pendiente.")
        return 2
    except Exception:
        print("ERROR_REANUDACION: consulta el estado guardado antes de repetir una decisión.")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
