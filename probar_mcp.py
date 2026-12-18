"""Prueba explícita del cliente MCP remoto. No inicia el agente ni modifica SQLite."""
import argparse
import asyncio
from datetime import datetime, timezone
from importlib.metadata import version
import json
from pathlib import Path
import time
from uuid import uuid4

from src.cliente_mcp_iecg import ENDPOINT, TEMAS, ErrorMCP, consultar_mcp

ROOT = Path(__file__).resolve().parent


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tema", choices=tuple(TEMAS), default="red_windows")
    args = p.parse_args()
    inicio = time.perf_counter()
    salida = {
        "etapa": "3.6.2",
        "modo": "PRUEBA_CLIENTE_MCP_SIN_INFERENCIA",
        "fecha_utc": datetime.now(timezone.utc).isoformat(),
        "servidor": ENDPOINT,
        "transporte": "STREAMABLE_HTTP",
        "sdk_mcp": version("mcp"),
        "tema": args.tema,
    }
    try:
        salida.update(asyncio.run(consultar_mcp(args.tema)))
        codigo = 0 if salida["estado"] == "MCP_CONSULTA_OK" else 3
    except ErrorMCP as e:
        salida.update(estado=e.codigo, resultado_verificado=False)
        codigo = 2
    except (Exception, KeyboardInterrupt) as e:
        # No se reproducen mensajes ni cuerpos de error externos.
        salida.update(estado="ERROR_CONEXION_MCP", tipo_error=type(e).__name__,
                      resultado_verificado=False)
        codigo = 1
    salida["resultado_verificado"] = codigo == 0
    salida["duracion_s"] = round(time.perf_counter() - inicio, 3)
    carpeta = ROOT / "docs" / "evidencias"
    carpeta.mkdir(parents=True, exist_ok=True)
    archivo = carpeta / f"mcp_prueba_{uuid4().hex}.json"
    archivo.write_text(json.dumps(salida, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(salida, ensure_ascii=False, indent=2))
    print(f"Evidencia local: {archivo.relative_to(ROOT)}")
    return codigo


if __name__ == "__main__":
    raise SystemExit(main())
