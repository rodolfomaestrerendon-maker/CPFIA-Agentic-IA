"""Contrato de entrada: se aceptan exclusivamente metadatos de pruebas sintéticas."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator

class SolicitudEntrada(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid")

    id_dispositivo: str = Field(min_length=4, max_length=4, pattern=r"^[0-9]{4}$")
    numero_usuarios: int = Field(ge=1)
    red_configurada: bool
    longitud_clave: int = Field(ge=0, description="Longitud declarada, no la contraseña")

    comentario_sintetico: str | None = Field(default=None, max_length=240)

    tema_soporte: Literal["red_windows", "openvino_genai", "red_y_openvino"] | None = None

    @model_validator(mode="after")
    def validar_tema(self):
        if self.tema_soporte is not None and not (self.comentario_sintetico or "").strip():
            raise ValueError("Tema requiere consulta explícita")
        return self

    @property
    def clave_cumple_minimo(self) -> bool:
        return self.longitud_clave >= 8
