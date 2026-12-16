"""Cuerpos de las operaciones internas de Convocatorias."""

from datetime import date

from pydantic import BaseModel


class ConvocatoriaEntrada(BaseModel):
    titulo: str
    texto: str = ""
    tipo: str = "individual"
    vigencia_inicio: date
    vigencia_fin: date
    programas: list[str] = []
    documentos: list[str] = []


class ListasPublicadasEntrada(BaseModel):
    programa: str
    nombre_programa: str = ""
    beneficiarios: list[dict] = []
    espera: list[dict] = []
    no_factibles: list[dict] = []
    pdf_base64: str
    tipo: str = "primera"
    sesion: str = ""
    acuerdo: str = ""
    fecha: str = ""


class ConvocatoriaCambio(BaseModel):
    titulo: str | None = None
    texto: str | None = None
    tipo: str | None = None
    vigencia_inicio: date | None = None
    vigencia_fin: date | None = None
    programas: list[str] | None = None
    documentos: list[str] | None = None
