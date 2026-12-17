"""Vista previa. El consumidor no proporciona el programa ni los datos de postulación."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class ConsultaParametros(BaseModel):
    model_config = ConfigDict(extra="forbid")
    medicion: dict[Annotated[str, Field(max_length=100)], str]


class Parametro(BaseModel):
    parametro: str
    medido: str
    umbral: str
    tono: Literal["cumple", "no_cumple", "registra", "no_aplica", "prioridad"]
    etiqueta: str


class LecturaParametros(BaseModel):
    referencia: int
    programa: str
    filas: list[Parametro] = Field(min_length=1)
