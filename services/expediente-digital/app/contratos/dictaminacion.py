"""Respuestas aceptadas por Expediente según el contrato interno de Dictaminación."""

from typing import Literal

from pydantic import BaseModel, Field

Resultado = Literal["aprobada", "lista_espera", "no_aprobada"]


class Juridico(BaseModel):
    marca: Literal["procedente", "no_procedente"]
    estado: Literal["dictaminada_juridico"]
    criterio: str
    error_documento: str


class Gabinete(BaseModel):
    puntuacion: int | None = Field(default=None, ge=0, le=100)
    conceptos: dict[str, Literal["factible", "no_factible"]] | None = None
    superficie_arbolada: str | None = None
    anp_federal: Literal["si", "no"] | None = None
    aprovechamiento_permitido: Literal["si", "no"] | None = None
    sobreposicion: Literal["si", "no"] | None = None


class Tecnico(BaseModel):
    marca: Literal["factible", "no_factible"]
    estado: Literal["dictaminada_tecnico"]
    gabinete: Gabinete
    superficie: str | None


class Situacion(BaseModel):
    referencia: int
    listos: bool
    en_lista: bool
    permitidos: list[Resultado]


class Asignada(BaseModel):
    referencia: int
    asignada: str | None


class Resuelta(BaseModel):
    referencia: int
    resultado: Resultado
    sesion: str
    acuerdo: str


class DecisionLista(BaseModel):
    referencia: int
    resultado: Resultado
    aviso: str


class Presencia(BaseModel):
    titulo: str
    presencia: Literal["", "estuvo", "no_estuvo"]


class Voto(Presencia):
    voto: str


class Asistencia(BaseModel):
    fecha: str
    reglamento: bool
    minimo: int
    presentes: int
    aprueban: int
    en_contra: int
    abstenciones: int
    votos: list[Voto]
    voz: list[Presencia]


class ProyeccionJuridica(BaseModel):
    """Acto confirmado por Dictaminación que Expediente materializa sin decidirlo."""

    operacion_id: str = Field(min_length=1, max_length=64)
    version: int = Field(ge=1)
    marca: Literal["procedente", "no_procedente"]
    estado: Literal["dictaminada_juridico"]
    revision: list[dict]
    criterio: str = ""
    emisor: str = ""


class ReversionProyeccion(BaseModel):
    operacion_id: str = Field(min_length=1, max_length=64)
    version: int = Field(ge=1)
    motivo: str = ""


class ProyeccionTecnica(BaseModel):
    """Acto técnico confirmado por Dictaminación que Expediente materializa."""

    operacion_id: str = Field(min_length=1, max_length=64)
    version: int = Field(ge=1)
    marca: Literal["factible", "no_factible"]
    estado: Literal["dictaminada_tecnico"]
    gabinete: dict = Field(default_factory=dict)
    superficie: str = ""
    justificacion: str = ""
    fundamentacion: str = ""
    excepciones: str = ""
    emisor: str = ""
    responsable_id: int = 0


class ActaResolucion(BaseModel):
    """Resolución confirmada por Dictaminación que Expediente proyecta."""

    id: int
    solicitud_id: int
    programa: str
    resultado: Resultado
    sesion: str
    acuerdo: str
    fecha: str
    motivo: str
    observaciones: str
    emisor: str
    version: int = Field(ge=0)
    vigente: bool
    estado_previo: str
    dictamen_juridico: str
    dictamen_tecnico: str
    origen: str
    revertido: bool
    motivo_reversion: str = ""


class PublicacionConfirmada(BaseModel):
    operacion_id: str = Field(min_length=1, max_length=64)
    programa: str
    sesion: str
    acuerdo: str
    fecha: str
    actos: list[ActaResolucion]
