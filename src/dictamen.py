"""Reglas deterministas del piloto: no certifican seguridad ni normativa legal."""
from pydantic import BaseModel, ConfigDict, Field, model_validator

class EsquemaEstricto(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

class ConsultaInventario(EsquemaEstricto):
    id_dispositivo: str = Field(min_length=4, max_length=4, pattern=r"^[0-9]{4}$")

class InventarioResultado(ConsultaInventario):
    registrado: bool
    vigente: bool
    max_perfiles: int = Field(ge=0)

    @model_validator(mode="after")
    def coherencia(self):
        if (not self.registrado and (self.vigente or self.max_perfiles != 0)) or (
            self.registrado and self.max_perfiles < 1
        ):
            raise ValueError("INVENTARIO_INCONSISTENTE")
        return self

class PoliticaResultado(EsquemaEstricto):
    version: str
    longitud_id: int = Field(ge=1)
    longitud_minima_clave: int = Field(ge=1)

class EvaluacionArgs(ConsultaInventario):
    numero_usuarios: int = Field(ge=1)
    red_configurada: bool
    clave_cumple_minimo: bool
    inventario: InventarioResultado
    politicas: PoliticaResultado

def calcular_dictamen(args: EvaluacionArgs) -> dict:
    motivos = []
    inv, pol = args.inventario, args.politicas

    if inv.id_dispositivo != args.id_dispositivo:
        motivos.append("INVENTARIO_NO_CORRESPONDE_A_SOLICITUD")
    if (pol.version, pol.longitud_id, pol.longitud_minima_clave) != ("DEMO-U3-v1", 4, 8):
        # El estado de la fase 3.1 solo certifica la comparación declarada con 8.
        # No se puede inferir conformidad para una política nueva o más exigente.
        motivos.append("POLITICA_NO_COMPATIBLE_CON_VALIDACION_PREVIA")
    if not inv.registrado:
        motivos.append("DISPOSITIVO_NO_REGISTRADO")
    else:
        if not inv.vigente:
            motivos.append("DISPOSITIVO_NO_VIGENTE")
        if args.numero_usuarios > inv.max_perfiles:
            motivos.append("LIMITE_PERFILES_EXCEDIDO")
    if not args.red_configurada:
        motivos.append("RED_NO_CONFIGURADA")
    if not args.clave_cumple_minimo:
        motivos.append("LONGITUD_CLAVE_INFERIOR_A_8")

    return {"elegible_tecnica": not motivos, "motivos": motivos}
