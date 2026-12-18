"""Prueba del servicio GitHub REST sin inferencia ni modificaciones a SQLite."""
import argparse
import asyncio
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import time
from uuid import uuid4

from src.cliente_rest_iecg import REPOSITORIOS, ErrorREST, consultar_rest

ROOT = Path(__file__).resolve().parent


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repositorio", choices=tuple(REPOSITORIOS), default="openvino_genai")
    args = p.parse_args()
    inicio = time.perf_counter()
    salida = {
        "etapa": "3.6.3",
        "modo": "PRUEBA_CLIENTE_REST_SIN_INFERENCIA",
        "fecha_utc": datetime.now(timezone.utc).isoformat(),
        "servidor": REPOSITORIOS[args.repositorio]["api_url"],
        "httpx": version("httpx"),
    }
    try:
        salida.update(asyncio.run(consultar_rest(args.repositorio)))
        codigo = 0
    except ErrorREST as e:
        salida.update(estado=e.codigo, codigo_http=e.codigo_http)
        codigo = 2
    except (Exception, KeyboardInterrupt) as e:
        salida.update(estado="ERROR_PRUEBA_REST", tipo_error=type(e).__name__)
        codigo = 1
    salida["resultado_verificado"] = codigo == 0
    salida["duracion_s"] = round(time.perf_counter() - inicio, 3)
    carpeta = ROOT / "docs" / "evidencias"
    carpeta.mkdir(parents=True, exist_ok=True)
    archivo = carpeta / f"rest_prueba_{uuid4().hex}.json"
    archivo.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(salida, ensure_ascii=False, indent=2))
    print(f"Evidencia local: {archivo.relative_to(ROOT)}")
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
