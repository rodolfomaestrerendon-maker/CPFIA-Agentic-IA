"""Reglas administrativas simuladas, derivadas del caso de la Unidad 3."""
from src.state import EstadoIECG

def evaluar_requisitos_basicos(estado: EstadoIECG) -> list[str]:
    """Devuelve códigos fijos de incumplimiento; no verifica una red real."""
    motivos = []
    if not estado["red_configurada"]:
        motivos.append("RED_NO_CONFIGURADA")
    if not estado["clave_cumple_minimo"]:
        motivos.append("LONGITUD_CLAVE_INFERIOR_A_8")
    return motivos
