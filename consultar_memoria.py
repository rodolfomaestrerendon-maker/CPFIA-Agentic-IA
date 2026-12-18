"""Inspecciona checkpoints de una solicitud sintética sin ejecutar el agente."""
import argparse
import json
from src.memoria import abrir_memoria, configurar_hilo, leer_estado, leer_historial
from src.graph import construir_grafo

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--hilo", required=True, help="thread_id de 32 caracteres del resultado")
    parser.add_argument("--historial", action="store_true", help="Incluye los pasos guardados")
    args = parser.parse_args()
    try:
        configurar_hilo(args.hilo)
        with abrir_memoria(existente=True) as memoria:
            # No se instancia OrquestadorLocal y jamás se invoca el grafo.
            grafo = construir_grafo(checkpointer=memoria, habilitar_hitl=True)
            consulta = leer_estado(grafo, args.hilo)
            if args.historial:
                consulta["historial"] = leer_historial(grafo, args.hilo)
        consulta["modo"] = "CONSULTA_MEMORIA_SIN_INFERENCIA"
        print(json.dumps(consulta, indent=2, ensure_ascii=False))
        return 0
    except (ValueError, FileNotFoundError, LookupError):
        print("No se pudo consultar: verifica el thread_id y que exista la base local.")
        return 2
    except Exception:
        print("ERROR_CONSULTA_MEMORIA")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
