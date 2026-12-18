"""Adaptador de inferencia local con Qwen3 y OpenVINO GenAI."""
from pathlib import Path
from time import perf_counter
from src.clasificacion import Clasificacion, construir_prompt, parsear_codigo, REGEX_CODIGOS

ROOT = Path(__file__).resolve().parents[1]
MODELO = ROOT / "modelos" / "qwen3-0.6b-int4"
NOMBRE = "OpenVINO/Qwen3-0.6B-int4-ov"

class OrquestadorLocal:
    def __init__(self, ruta: Path = MODELO):
        self.ruta = ruta
        self._pipeline = None
        self.ultimo_error_tipo = None

    def __call__(self, comentario: str) -> Clasificacion:
        inicio = perf_counter()
        self.ultimo_error_tipo = None
        try:
            import openvino_genai
            if self._pipeline is None:
                if not (self.ruta / "openvino_model.xml").is_file():
                    raise FileNotFoundError("Modelo local no disponible")
                self._pipeline = openvino_genai.LLMPipeline(str(self.ruta), "CPU")
            # Restringe la generación a un dígito permitido desde el decodificador.
            # No hay fallback a una etiqueta inventada: si falla, revisión manual.
            restriccion = openvino_genai.StructuredOutputConfig(regex=REGEX_CODIGOS)
            cfg = openvino_genai.GenerationConfig(
                max_new_tokens=8,
                do_sample=False,
                structured_output_config=restriccion,
            )
            resultado = self._pipeline.generate([construir_prompt(comentario)], cfg)
            salida = resultado.texts[0]
            categoria = parsear_codigo(salida)
            latencia = round(perf_counter() - inicio, 3)
            if categoria is None:
                return Clasificacion("AMBIGUO", "FORMATO_INVALIDO", NOMBRE, latencia)
            return Clasificacion(categoria, "VALIDA", NOMBRE, latencia)
        except Exception as exc:
            self.ultimo_error_tipo = type(exc).__name__
            return Clasificacion("AMBIGUO", "ERROR_MODELO", NOMBRE, round(perf_counter() - inicio, 3))
