"""Proyecciones de la lista. Las referencias internas se completan localmente."""

from typing import Literal

from pydantic import BaseModel, Field


class Cotizacion(BaseModel):
    referencia: int
    monto: float | None = Field(allow_inf_nan=False)
    detalle: str
    modalidad: str


class Puesto(BaseModel):
    id: str
    nombre: str


class Integracion(BaseModel):
    votos: list[Puesto]
    voz: list[Puesto]
    reglamento: bool
    audiencia: bool
    organo: str
    quorum: int = Field(ge=0)
    obligatorios: list[str]


class Exclusion(BaseModel):
    referencia: int
    motivo: str


class Calculo(BaseModel):
    motivo: str
    factores: str
    puntaje: int | None = None
    hectareas: float | None = Field(allow_inf_nan=False)
    monto: float | None = Field(allow_inf_nan=False)
    detalle: str
    modalidad: str
    corte: Literal["beneficiario", "espera", "sin_cuota"]
    motivo_espera: str


class Ordenada(Calculo):
    referencia: int


class Resumen(BaseModel):
    bolsa: int = Field(ge=0)
    queda: float = Field(ge=0, allow_inf_nan=False)
    comite: Integracion


class Tablero(Resumen):
    ordenadas: list[Ordenada]
    no_factibles: list[Exclusion]
    pendientes: list[int]


class Predio(BaseModel):
    id: int
    folio: str
    nombre_predio: str
    municipio: str
    delegacion: str


class Factible(Calculo):
    fila: Predio
    ajuste: str | None


class NoFactible(BaseModel):
    fila: Predio
    motivo: str


class VistaPrograma(Resumen):
    ordenadas: list[Factible]
    no_factibles: list[NoFactible]
    pendientes: int
    publicada: bool
