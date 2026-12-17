"""Entrada de sesión y lista. Mantiene los nombres del contrato público."""

from datetime import date

from pydantic import BaseModel


class RenglonLista(BaseModel):
    solicitud_id: int
    corte: str
    modalidad: str = ""
    superficie: str | None = None
    monto: str | None = None
    motivo: str = ""
    lugar: int | None = None


class AsientoAcuse(BaseModel):
    id: str
    presencia: str = ""
    voto: str = ""


class AcuseEntrada(BaseModel):
    programa: str
    sesion: str = ""
    acuerdo: str = ""
    fecha: str = ""
    asientos: list[AsientoAcuse] = []


class PublicarListasEntrada(BaseModel):
    programa: str
    renglones: list[RenglonLista] = []
    tipo: str = "primera"
    sesion: str = ""
    acuerdo: str = ""
    fecha: date | None = None
    motivo: str = ""
    audiencia: bool = False


class MaterializarAcuse(BaseModel):
    """Acta ya decidida por Dictaminación que Expediente convierte en documento."""

    cuerpo: AcuseEntrada
    evaluacion: dict
