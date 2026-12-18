"""Evaluación de aceptación con Qwen local, trazas SQLite aisladas y exportación JSON/CSV."""
import argparse
from contextlib import ExitStack
import csv
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import AsyncMock, patch
from uuid import uuid4

from pydantic import ValidationError
from src.cliente_rest_iecg import ErrorREST
from src.evaluacion_iecg import CASOS, entrada, criterios, resumir_por_caso
from src.graph import construir_grafo
from src.hitl import iniciar_hilo_hitl, reanudar_hilo
from src.inventario import inicializar_bd
from src.memoria import abrir_memoria, leer_estado, leer_historial
from src.orquestador import OrquestadorLocal
from src.schemas import SolicitudEntrada
from src.state import crear_estado
from src.store_langgraph import StoreSQLiteLocal
from probar_resiliencia import MCP, REST


def evaluar_caso(caso, repeticion, modelo, servicios_reales):
    inicio = perf_counter()
    h = uuid4().hex
    modo = "REAL_AUTORIZADO" if caso.id == "N3" and servicios_reales else (
        "SIMULADO" if caso.escenario != "NINGUNO" else "NO_SOLICITADO")
    fila = {"caso": caso.id, "tipo": caso.tipo, "descripcion": caso.descripcion,
            "repeticion": repeticion, "esperado": caso.estado,
            "herramientas_esperadas": list(caso.herramientas), "modo_servicios_externos": modo,
            "ajuste_previo": caso.ajuste, "id_evaluacion": h}
    estado = {}
    meta = {}
    traza = []
    memoria_verificada = False
    hubo_pausa = False
    try:
        solicitud = SolicitudEntrada.model_validate(entrada(caso))
    except ValidationError as e:
        estado = {"estado": "ENTRADA_INVALIDA", "herramientas_llamadas": [], "elegible_alta": False,
                  "motivos": sorted({x["type"] for x in e.errors(include_input=False)})}
        meta = {"grafo_finalizado": None, "requiere_decision_humana": False}
    else:
        try:
            with TemporaryDirectory(prefix="iecg_evaluacion_") as tmp, ExitStack() as pila:
                raiz = Path(tmp)
                bd = raiz / "inventario.sqlite3"
                inicializar_bd(bd)
                if modo != "REAL_AUTORIZADO":
                    mcp = AsyncMock(return_value=MCP) if caso.escenario in {"EXITO", "CUOTA_REST"} else AsyncMock(side_effect=AssertionError("LLAMADA_NO_PREVISTA"))
                    if caso.escenario == "EXITO":
                        rest = AsyncMock(return_value=REST)
                    elif caso.escenario == "CUOTA_REST":
                        rest = AsyncMock(side_effect=ErrorREST("LIMITE_API_REST", 429))
                    else:
                        rest = AsyncMock(side_effect=AssertionError("LLAMADA_NO_PREVISTA"))
                    pila.enter_context(patch("src.servicios_externos.consultar_mcp", mcp))
                    pila.enter_context(patch("src.servicios_externos.consultar_rest", rest))
                with abrir_memoria(raiz / "memoria.sqlite3") as saver:
                    g = construir_grafo(bd, modelo, solicitud.comentario_sintetico,
                                         checkpointer=saver, store=StoreSQLiteLocal(raiz / "store.sqlite3"),
                                         habilitar_hitl=True, habilitar_servicios_externos=caso.externos)
                    estado, meta = iniciar_hilo_hitl(g, saver, crear_estado(solicitud, h), h)
                    hubo_pausa = meta.get("requiere_decision_humana") is True
                    if caso.aprobar and hubo_pausa:
                        estado, meta = reanudar_hilo(g, h, "APROBAR")
                    memoria_verificada = leer_estado(g, h)["estado_recuperado"] == estado
                    traza = leer_historial(g, h)
                if modo != "REAL_AUTORIZADO":
                    esperadas = 1 if caso.escenario in {"EXITO", "CUOTA_REST"} else 0
                    fila["dobles_invocados_correctamente"] = mcp.await_count == rest.await_count == esperadas
        except Exception as e:
            estado = {"estado": "ERROR_EVALUACION", "herramientas_llamadas": [], "elegible_alta": False}
            fila["tipo_error_ejecucion"] = type(e).__name__
    checks = criterios(caso, estado, meta, len(traza), memoria_verificada, hubo_pausa, servicios_reales)
    if "dobles_invocados_correctamente" in fila:
        checks["invocaciones_simuladas_esperadas"] = fila["dobles_invocados_correctamente"]
    fila.update({
        "obtenido": estado.get("estado"), "herramientas_llamadas": estado.get("herramientas_llamadas", []),
        "categoria_modelo": estado.get("categoria_modelo"), "categoria_final": estado.get("categoria"),
        "criterio_intencion": estado.get("criterio_intencion"), "latencia_modelo_s": estado.get("latencia_modelo_s"),
        "latencia_total_s": round(perf_counter() - inicio, 3),
        "motivos": estado.get("motivos", []), "elegible_alta": estado.get("elegible_alta"),
        "estado_servicios_externos": estado.get("estado_servicios_externos"),
        "resultado_mcp": estado.get("resultado_mcp"), "resultado_rest": estado.get("resultado_rest"),
        "auditoria_servicios": estado.get("auditoria_servicios", []),
        "grafo_finalizado": meta.get("grafo_finalizado"), "memoria_temporal_verificada": memoria_verificada,
        "hubo_pausa_hitl": hubo_pausa, "traza_local": traza,
        "criterios": checks, "aprobado": all(checks.values()),
    })
    return fila


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repeticiones", type=int, choices=(1, 2, 3), default=2)
    p.add_argument("--servicios-reales", action="store_true", help="Autoriza MCP y REST reales exclusivamente en N3")
    args = p.parse_args()
    modelo = OrquestadorLocal()
    # Reutilizamos el pipeline; primera inferencia incluye el costo de carga.
    raiz = Path(__file__).resolve().parent / "docs" / "evidencias"
    raiz.mkdir(parents=True, exist_ok=True)
    filas = []
    for rep in range(1, args.repeticiones + 1):
        for caso in CASOS:
            fila = evaluar_caso(caso, rep, modelo, args.servicios_reales)
            filas.append(fila)
            print(f"{rep} | {caso.id} {caso.tipo} | {'OK' if fila['aprobado'] else 'NO_CONFORME'} | "
                  f"{fila['obtenido']} | {fila['modo_servicios_externos']} | {fila['latencia_total_s']:.3f}s", flush=True)
    aprobadas = sum(f["aprobado"] for f in filas)
    informe = {"etapa": "3.6.6", "modo_inferencia": "QWEN_LOCAL",
               "fecha_utc": datetime.now(timezone.utc).isoformat(),
               "servicios_reales_N3": args.servicios_reales, "repeticiones": args.repeticiones,
               "casos": len(CASOS), "ejecuciones": len(filas), "aprobadas": aprobadas,
               "resultado_verificado": aprobadas == len(filas),
               "estabilidad": resumir_por_caso(filas),
               "trazado": "CHECKPOINTER_SQLITE_LOCAL_NO_LANGSMITH",
               "resultados": filas}
    base = raiz / ("evaluacion_integral_" + uuid4().hex)
    j = base.with_suffix(".json")
    c = base.with_suffix(".csv")
    j.write_text(json.dumps(informe, ensure_ascii=False, indent=2), encoding="utf-8")
    columnas = ["caso", "tipo", "descripcion", "repeticion", "esperado", "obtenido", "aprobado",
                "herramientas_esperadas", "herramientas_llamadas", "categoria_modelo", "categoria_final",
                "criterio_intencion", "modo_servicios_externos", "latencia_modelo_s", "latencia_total_s",
                "estado_servicios_externos", "motivos", "ajuste_previo", "id_evaluacion"]
    with c.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=columnas)
        w.writeheader()
        for r in filas:
            w.writerow({k: " | ".join(r[k]) if isinstance(r.get(k), list) else r.get(k) for k in columnas})
    print(json.dumps({k: v for k, v in informe.items() if k not in {"resultados", "estabilidad"}}, ensure_ascii=False, indent=2))
    print(f"Evidencia JSON: {j.relative_to(raiz.parent.parent)}")
    print(f"Matriz CSV: {c.relative_to(raiz.parent.parent)}")
    return 0 if informe["resultado_verificado"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
