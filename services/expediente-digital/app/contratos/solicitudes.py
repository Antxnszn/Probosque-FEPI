"""Los nombres se conservan en el esquema OpenAPI interno."""

from datetime import date

from pydantic import BaseModel, Field, StrictFloat, StrictInt, StrictStr


class PersonaEntrada(BaseModel):
    papel: str
    nombre: str
    cargo: str = ""
    tipo_identificacion: str = ""
    sin_domicilio: bool = False
    primer_apellido: str = ""
    segundo_apellido: str = ""
    fecha_nacimiento: date | None = None
    sexo: str = ""
    estado_civil: str = ""
    grado_estudios: str = ""
    folio_identificacion: str = ""
    nacionalidad: str = ""
    entidad_nacimiento: str = ""
    curp: str = ""
    telefono_fijo: str = ""
    celular: str = ""
    correo: str = ""
    red_social: str = ""
    calle: str = ""
    numero_exterior: str = ""
    numero_interior: str = ""
    entre_calles: str = ""
    y_calle: str = ""
    referencia_domicilio: str = ""
    colonia: str = ""
    localidad_domicilio: str = ""
    municipio_domicilio: str = ""
    entidad_domicilio: str = ""
    codigo_postal: str = ""


class RefrendoEntrada(BaseModel):
    anio: int
    folio: str = ""


class SolicitudEntrada(BaseModel):
    convocatoria_id: int
    programa: str
    tipo: str
    municipio: str
    delegacion: str
    personas: list[PersonaEntrada]
    etiqueta: str = ""
    grupo: str = ""
    documentacion_en_probosque: bool = False
    declaratoria_sin_litigio: bool = False
    aviso_privacidad: bool = False
    nombre_predio: str = ""
    localidad: str = ""
    programa_manejo: bool = False
    tiene_certificado: bool = False
    tipo_certificado: str = ""
    datos_tecnicos: dict[str, str] = Field(default_factory=dict)
    refrendos: list[RefrendoEntrada] = []


class PoligonoEntrada(BaseModel):
    vertices: list[dict]


class CitaVisitaEntrada(BaseModel):
    fecha: date
    lugar: str
    hora: str = ""
    tecnico: str = ""
    indicaciones: str = ""
    responsable_nombre: str = ""


class InformeVisitaEntrada(BaseModel):
    version: int = Field(ge=0)
    estado: str = 'borrador'
    fecha_visita: date | None = None
    tecnico: str = Field(default='', max_length=200)
    observaciones: str = Field(default='', max_length=4000)
    datos: dict = Field(default_factory=dict)
    documentos: list[int] = Field(default_factory=list)
    responsable_nombre: str = ""


class ValidacionSuperficieEntrada(BaseModel):
    comprobada: StrictStr | StrictInt | StrictFloat | None = None
    observaciones: str = ""


class EnvioEntrada(BaseModel):
    documentos: list[str] = []


class ConsultaRequisitosEntrada(BaseModel):
    solicitud_id: int | None = None
    solicitud: dict
    documentos: list[str] = []


class MarcaDocumento(BaseModel):
    archivo_id: int
    correcto: bool
    nota: str = ""
    nota_subsanacion: str = ""
    version: int = 0


class BorradorMarca(BaseModel):
    archivo_id: int
    correcto: bool | None = None
    nota: str = ""
    nota_subsanacion: str = ""
    version: int = 0


class BorradorRevision(BaseModel):
    documentos: list[BorradorMarca]


class ComprobanteEntrada(BaseModel):
    folio: str = ""
    quien_recibio: str = ""
    fecha_recepcion: date | None = None
    observaciones: str = ""
    lugar_visita: str = ""
    fecha_visita: date
    documentos: list[MarcaDocumento] = []


class CorreccionEntrada(BaseModel):
    correccion: str = ""
    fecha_limite: date
    origen: str = ""
    documentos: list[MarcaDocumento] = []


class SuperficieAsignadaEntrada(BaseModel):
    superficie: str | None = None
