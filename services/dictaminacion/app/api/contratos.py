"""Contratos de salida de evaluación. Los documentos quedan en el servicio solicitante."""

from typing import Literal

from pydantic import BaseModel, Field

from app.general.parametros import Parametro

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


class Ordenada(BaseModel):
    referencia: int
    motivo: str
    factores: str
    puntaje: int | None = None
    hectareas: float | None = Field(allow_inf_nan=False)
    monto: float | None = Field(allow_inf_nan=False)
    detalle: str
    modalidad: str
    corte: Literal["beneficiario", "espera", "sin_cuota"]
    motivo_espera: str


class Tablero(BaseModel):
    ordenadas: list[Ordenada]
    no_factibles: list[Exclusion]
    pendientes: list[int]
    bolsa: int = Field(ge=0)
    queda: float = Field(ge=0, allow_inf_nan=False)
    comite: Integracion


class LecturaParametros(BaseModel):
    referencia: int
    programa: str
    filas: list[Parametro] = Field(min_length=1)


class EmisionJuridica(BaseModel):
    """Comando del acto. El contexto procede del custodio documental."""

    contexto: dict
    procede: str
    documentos: list[dict] = Field(default_factory=list)
    emisor: str = ""


class ActoJuridico(BaseModel):
    solicitud_id: int
    programa: str
    marca: str
    estado: str
    criterio: str
    revision: list[dict]
    emisor: str
    version: int = Field(ge=0)
    estado_previo: str
    dictamen_previo: str
    revision_previa: list[dict]
    documento_estado: str
    documento_id: int | None = None
    documento_ruta: str = ""
    documento_huella: str = ""
    origen: str = ""
    revertido: bool
    creado_en: str | None = None
    actualizado_en: str | None = None


class DocumentoJuridico(BaseModel):
    documento_id: int = Field(gt=0)
    ruta: str = Field(min_length=1)
    huella: str = Field(min_length=1, max_length=64)


class ReversionJuridica(BaseModel):
    motivo: str = Field(min_length=1)


class ImportacionJuridica(BaseModel):
    lote: str = Field(default="mig-01", min_length=1, max_length=20)
    registros: list[dict]


class ReconciliacionJuridica(BaseModel):
    registros: list[dict]


class ReversionImportacion(BaseModel):
    lote: str = Field(min_length=1, max_length=20)


class EmisionTecnica(BaseModel):
    """Comando del dictamen técnico. El contexto procede del custodio documental."""

    contexto: dict
    marca: str
    superficie_factible: str = ""
    justificacion_superficie: str = ""
    fundamentacion: str = ""
    excepciones: str = ""
    superficie_arbolada: str = ""
    anp_federal: str = ""
    aprovechamiento_permitido: str = ""
    sobreposicion_gabinete: str = ""
    puntuacion: str = ""
    conceptos: str = ""
    emisor: str = ""


class ActoTecnico(BaseModel):
    solicitud_id: int
    programa: str
    marca: str
    estado: str
    gabinete: dict
    superficie: str
    justificacion: str
    fundamentacion: str
    excepciones: str
    emisor: str
    version: int = Field(ge=0)
    estado_previo: str
    dictamen_previo: str
    datos_previos: dict
    documento_estado: str
    documento_id: int | None = None
    documento_ruta: str = ""
    documento_huella: str = ""
    origen: str = ""
    responsable_id: int = 0
    revertido: bool
    creado_en: str | None = None
    actualizado_en: str | None = None


class EmisionSesion(BaseModel):
    """Acta de una sesión del Comité, con la asistencia y votación capturadas."""

    programa: str
    sesion: str
    acuerdo: str
    fecha: str
    asientos: list[dict] = Field(default_factory=list)
    version: int = Field(default=0, ge=0)


class ActaComite(BaseModel):
    id: int
    programa: str
    sesion: str
    acuerdo: str
    fecha: str
    asientos: list[dict]
    evaluacion: dict
    version: int = Field(ge=0)
    revertido: bool
    creado_en: str | None = None
    actualizado_en: str | None = None


class EmisionResolucion(BaseModel):
    """Comando del acta de resolución. El contexto procede del custodio documental."""

    contexto: dict
    observaciones: str = ""
    emisor: str = ""
    version: int = Field(default=0, ge=0)


class ActaResolucion(BaseModel):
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
    creado_en: str | None = None
    actualizado_en: str | None = None


class PublicacionConfirmada(BaseModel):
    operacion_id: str
    programa: str
    sesion: str
    acuerdo: str
    fecha: str
    actos: list[ActaResolucion]


class EmisionComision(BaseModel):
    """Verificación de campo de la Comisión de Verificación Técnica del FIPASAHEM."""

    contexto: dict
    version: int = Field(default=0, ge=0)


class ActaComision(BaseModel):
    id: int
    solicitud_id: int
    programa: str
    visita: str
    acuerdo: str
    fecha: str
    puntaje: int = Field(ge=0, le=100)
    aval: bool
    integrantes: list[dict]
    anexo: dict
    observaciones: str
    irregularidades: list[dict]
    referencia_documental: str
    emisor: str
    version: int = Field(ge=0)
    vigente: bool
    estado_previo: str
    dictamen_juridico: str
    dictamen_tecnico: str
    puntaje_tecnico: int | None = None
    revertido: bool
    motivo_reversion: str = ""
    creado_en: str | None = None
    actualizado_en: str | None = None


class IntegracionComision(BaseModel):
    programa: str
    asientos: list[Puesto]
    fundamento: str
    nota: str
