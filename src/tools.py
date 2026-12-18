"""Herramientas LangChain con esquemas Pydantic y ruta de BD fijada por el programa."""
from pathlib import Path
from langchain_core.tools import tool
from src.dictamen import (ConsultaInventario, EsquemaEstricto, EvaluacionArgs,
                         InventarioResultado, PoliticaResultado, calcular_dictamen)
from src.inventario import consultar_dispositivo, consultar_politica

class SinArgumentos(EsquemaEstricto):
    pass

def construir_herramientas(ruta_bd: Path):
    @tool(args_schema=ConsultaInventario)
    def consultar_inventario_iecg(id_dispositivo: str) -> dict:
        """Consulta un ID interno de cuatro dígitos del inventario sintético, en solo lectura."""
        return InventarioResultado.model_validate(
            consultar_dispositivo(ruta_bd, id_dispositivo)
        ).model_dump()

    @tool(args_schema=SinArgumentos)
    def consultar_politicas_iecg() -> dict:
        """Recupera las reglas internas de demostración de la Unidad 3."""
        return PoliticaResultado.model_validate(consultar_politica(ruta_bd)).model_dump()

    @tool(args_schema=EvaluacionArgs)
    def evaluar_normativa_iecg(
        id_dispositivo: str, numero_usuarios: int, red_configurada: bool,
        clave_cumple_minimo: bool, inventario: InventarioResultado,
        politicas: PoliticaResultado,
    ) -> dict:
        """Evalúa la elegibilidad técnica del caso sintético; no autoriza el alta."""
        datos = EvaluacionArgs.model_validate({
            "id_dispositivo": id_dispositivo, "numero_usuarios": numero_usuarios,
            "red_configurada": red_configurada, "clave_cumple_minimo": clave_cumple_minimo,
            "inventario": inventario, "politicas": politicas,
        })
        return calcular_dictamen(datos)

    return consultar_inventario_iecg, consultar_politicas_iecg, evaluar_normativa_iecg
