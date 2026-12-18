"""Consulta registros transversales por dispositivo sintético; sin inferencia."""
import argparse
import json
from src.memoria_operativa import namespace_dispositivo
from src.store_langgraph import StoreSQLiteLocal

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dispositivo", required=True)
    args = p.parse_args()
    try:
        ns = namespace_dispositivo(args.dispositivo)
        store = StoreSQLiteLocal(existente=True)
        registros = store.search(ns, limit=101)
        print(json.dumps({
            "modo": "CONSULTA_STORE_SIN_INFERENCIA",
            "namespace": ns, "registros_mostrados": min(100, len(registros)),
            "hay_mas_registros": len(registros) > 100,
            "registros": [
                {"thread_id": x.key, "valor": x.value, "fecha_utc": x.created_at.isoformat()}
                for x in registros[:100]
            ],
        }, ensure_ascii=False, indent=2))
        return 0
    except (ValueError, FileNotFoundError):
        print("Verifica el identificador sintético y que exista el Store.")
        return 2
    except Exception:
        print("ERROR_CONSULTA_STORE")
        return 1

if __name__ == "__main__":
    raise SystemExit(main())
