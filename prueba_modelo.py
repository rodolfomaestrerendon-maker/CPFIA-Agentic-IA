"""Prueba de inferencia local de iECG Agent Local (datos sintéticos)."""

import json
import sys
import time
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path

import openvino_genai
import psutil

ROOT = Path(__file__).resolve().parent
MODEL = ROOT / "modelos" / "qwen3-0.6b-int4"
REPO = "OpenVINO/Qwen3-0.6B-int4-ov"
PROMPT = (
    "Responde en español y en una frase: "
    "¿Por qué se debe verificar el identificador de un dispositivo "
    "antes de registrar su alta administrativa? /no_think"
)

def main():
    for filename in ("openvino_model.xml", "openvino_model.bin"):
        if not (MODEL / filename).is_file():
            print(f"[FALTA] Archivo del modelo: {filename}")
            print("Descarga el modelo en modelos/qwen3-0.6b-int4.")
            return 1

    process = psutil.Process()
    print("=== iECG Agent Local | Prueba de inferencia ===")
    print(f"Modelo: {REPO}")
    print("Dispositivo: CPU")
    print(f"OpenVINO GenAI: {version('openvino-genai')}")

    start = time.perf_counter()
    pipeline = openvino_genai.LLMPipeline(str(MODEL), "CPU")
    load_seconds = time.perf_counter() - start

    config = openvino_genai.GenerationConfig()
    config.max_new_tokens = 128
    config.do_sample = False

    print("Generando respuesta local...")
    start = time.perf_counter()
    result = pipeline.generate([PROMPT], config)
    inference_seconds = time.perf_counter() - start
    response = result.texts[0].strip()

    metrics = result.perf_metrics
    tokens = metrics.get_num_generated_tokens()
    throughput = metrics.get_throughput().mean
    rss_mib = process.memory_info().rss / (1024 ** 2)

    report = {
        "fecha_utc": datetime.now(timezone.utc).isoformat(),
        "estado": "INFERENCIA_EJECUTADA" if response else "RESPUESTA_VACIA",
        "modelo": REPO,
        "motor": "OpenVINO GenAI",
        "version_genai": version("openvino-genai"),
        "dispositivo": "CPU",
        "entrada_sintetica": PROMPT,
        "respuesta": response,
        "carga_segundos": round(load_seconds, 3),
        "inferencia_segundos": round(inference_seconds, 3),
        "tokens_generados": tokens,
        "tokens_por_segundo": round(throughput, 2),
        "rss_mib_al_final": round(rss_mib, 2),
        "calidad_respuesta": "Pendiente de revisión humana",
    }

    print(f"\nRespuesta: {response or '(vacía)'}")
    print(f"Carga: {load_seconds:.2f} s")
    print(f"Inferencia: {inference_seconds:.2f} s")
    print(f"Tokens: {tokens} | Velocidad: {throughput:.2f} tokens/s")
    print(f"RAM del proceso al final (RSS): {rss_mib:.2f} MiB")

    evidence = ROOT / "docs" / "evidencias" / "prueba_modelo.json"
    evidence.parent.mkdir(parents=True, exist_ok=True)
    evidence.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Evidencia: {evidence.relative_to(ROOT)}")
    print(f"[{report['estado']}] Calidad pendiente de revisión humana.")
    return 0 if response else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"[ERROR] {type(exc).__name__}: {exc}", file=sys.stderr)
        sys.exit(1)
