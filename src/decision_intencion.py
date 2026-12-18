"""Segunda capa de enrutamiento para el prototipo administrativo sintético.

No entrena ni modifica el LLM. Las reglas son conservadoras, no un analizador
lingüístico exhaustivo. Solo una petición explícita corroborada por el modelo
puede pasar a las herramientas de lectura; nunca hay alta real.
"""
import re
from dataclasses import dataclass
from src.clasificacion import CATEGORIAS, Clasificacion, normalizar

@dataclass(frozen=True)
class Decision:
    categoria: str
    estado: str
    criterio: str

# Usar varias expresiones generales, no comparar con frases exactas de pruebas.
DOMINIO = re.compile(r"\b(?:iecg|dispositivo\w*|equipo\w*|tramite\w*|alta|activacion|registro|administrativ\w*)\b")
PREGUNTA_INFO = re.compile(
    r"^\s*[¿¡]?\s*(?:como|donde|cuando|cual(?:es)?|que|cuanto(?:s|a|as)?|"
    r"puedes (?:indicarme|explicarme|informarme)|quisiera saber|quiero saber|"
    r"necesito saber|(?:solicito|necesito|quiero) informacion)\b"
)
PETICION_ALTA = re.compile(
    r"^\s*(?:por favor[,]?\s+)?(?:solicito|quiero|deseo|necesito|pido)\s+"
    r"(?:que\s+(?:se\s+)?|el\s+|la\s+|un\s+|una\s+)*"
    r"(?:registrar|registre|registro|activar|active|activacion|dar\s+de\s+alta|alta)\b"
)
INCERTIDUMBRE = re.compile(
    r"\b(?:no|nunca|sin|quizas|tal vez|dudo|dudas?|algo|no se|"
    r"no estoy segur[oa]|todavia|si se puede|ejemplo|hipotetic\w*|simula\w*)\b"
)
# Evitar que una consulta mixta o una petición citada habilite herramientas.
PETICION_ADICIONAL = re.compile(
    r"\b(?:solicito|quiero|deseo|necesito|pido)\s+"
    r"(?:que\s+(?:se\s+)?|el\s+|la\s+|un\s+|una\s+)*"
    r"(?:registrar|registre|registro|activar|active|activacion|dar\s+de\s+alta|alta)\b"
)

def resolver_intencion(texto: str, modelo: Clasificacion) -> Decision:
    """Separa categoría LLM de decisión final; datos ambiguos no abren el flujo."""
    if modelo.estado != "VALIDA" or modelo.categoria not in CATEGORIAS:
        estado = modelo.estado if modelo.estado in {"ERROR_MODELO", "FORMATO_INVALIDO"} else "ERROR_MODELO"
        return Decision("AMBIGUO", estado, "FALLO_CLASIFICACION_MODELO")

    t = normalizar(texto).strip()
    dominio = bool(DOMINIO.search(t))
    pregunta = bool(PREGUNTA_INFO.search(t))
    peticion = bool(PETICION_ALTA.search(t))
    duda = bool(INCERTIDUMBRE.search(t))
    # Evitar elevar citas, negaciones o solicitudes no inequívocas.
    citas = any(c in t for c in ('"', "'", '«', '»', '“', '”'))
    mixta = (pregunta and bool(PETICION_ADICIONAL.search(t))) or (peticion and ("?" in t or "¿" in t))

    if duda or mixta or citas:
        estado = "VALIDA" if modelo.categoria == "AMBIGUO" else "REVISION_SEMANTICA"
        return Decision("AMBIGUO", estado, "INTENCION_NO_INEQUIVOCA")

    if dominio and pregunta:
        if modelo.categoria == "FUERA_DE_ALCANCE":
            return Decision("AMBIGUO", "REVISION_SEMANTICA", "DESACUERDO_CONSULTA_FUERA_ALCANCE")
        if modelo.categoria == "CONSULTA_TECNICA":
            return Decision("CONSULTA_TECNICA", "VALIDA", "CONSULTA_COINCIDE_MODELO")
        # Corrección solo hacia una ruta de soporte, sin herramientas.
        return Decision("CONSULTA_TECNICA", "VALIDA_REGLA_CONSULTA", "CONSULTA_EXPLICITA_RECTIFICA_MODELO")

    if dominio and peticion:
        if modelo.categoria == "ALTA_Y_ACTIVACION":
            return Decision("ALTA_Y_ACTIVACION", "VALIDA", "ALTA_EXPLICITA_COINCIDE_MODELO")
        return Decision("AMBIGUO", "REVISION_SEMANTICA", "ALTA_NO_CORROBORADA_MODELO")

    if modelo.categoria == "ALTA_Y_ACTIVACION":
        return Decision("AMBIGUO", "REVISION_SEMANTICA", "ALTA_NO_EXPLICITA")
    # Las demás rutas son de solo derivación o revisión, no de lectura de inventario.
    return Decision(modelo.categoria, "VALIDA", "RUTA_NO_ACTIVACION_MODELO")
