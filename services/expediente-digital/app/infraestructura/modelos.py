from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, Float, ForeignKey, Index, Integer, String, Text, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infraestructura.base_datos import Base

from app.general.postulacion import DELEGACIONES as DELEGACIONES

ESTADOS = {
    "borrador",
    "enviada",
    "subsanacion",
    "recibida",
    "remitida",
    "dictaminada_juridico",
    "dictaminada_tecnico",
    "resuelta",
    "formalizada",
    "seguimiento",
    "cerrada",
    "archivada",
}

LECTURA = {
    "convocatorias",
    "coordinacion_delegaciones",
    "unidad_juridica",
    "area_tecnica",
    "comite",
    "administracion_finanzas",
    "seguimiento",
}


class Solicitud(Base):
    __tablename__ = "solicitud"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cuenta_id: Mapped[int] = mapped_column(Integer, nullable=False)
    convocatoria_id: Mapped[int] = mapped_column(Integer, nullable=False)
    programa: Mapped[str] = mapped_column(String(8), nullable=False)
    nombre_solicitante: Mapped[str] = mapped_column(String(200), nullable=False)
    nombre_beneficiario: Mapped[str] = mapped_column(String(200), default="")
    identificacion: Mapped[str] = mapped_column(String(40), default="")
    representacion_legal: Mapped[str] = mapped_column(String(200), default="")
    municipio: Mapped[str] = mapped_column(String(120), default="")
    delegacion: Mapped[str] = mapped_column(String(80), nullable=False)
    estado: Mapped[str] = mapped_column(String(32), default="borrador")
    superficie_ha: Mapped[float] = mapped_column(Float, default=0)
    folio: Mapped[str] = mapped_column(String(40), default="")
    prefolio: Mapped[str] = mapped_column(String(40), default="")
    firma_codigo: Mapped[str] = mapped_column(String(32), default="")
    entregado_en: Mapped[datetime | None] = mapped_column(DateTime)
    quien_recibio: Mapped[str] = mapped_column(String(200), default="")
    fecha_recepcion: Mapped[date | None] = mapped_column(Date)
    observaciones: Mapped[str] = mapped_column(Text, default="")
    lugar_visita: Mapped[str] = mapped_column(String(200), default="")
    fecha_visita: Mapped[date | None] = mapped_column(Date)
    cita_visita: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    informe_visita: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    correccion: Mapped[str] = mapped_column(Text, default="")
    fecha_limite_subsanacion: Mapped[date | None] = mapped_column(Date)
    wkt: Mapped[str] = mapped_column(Text, default="")
    tipo: Mapped[str] = mapped_column(String(32), default="persona_fisica")
    etiqueta: Mapped[str] = mapped_column(String(32), default="")
    grupo: Mapped[str] = mapped_column(String(240), default="")
    documentacion_en_probosque: Mapped[bool] = mapped_column(Boolean, default=False)
    declaratoria_sin_litigio: Mapped[bool] = mapped_column(Boolean, default=False)
    aviso_privacidad: Mapped[bool] = mapped_column(Boolean, default=False)
    nombre_predio: Mapped[str] = mapped_column(String(200), default="")
    localidad: Mapped[str] = mapped_column(String(160), default="")
    programa_manejo: Mapped[bool] = mapped_column(Boolean, default=False)
    tiene_certificado: Mapped[bool] = mapped_column(Boolean, default=False)
    tipo_certificado: Mapped[str] = mapped_column(String(120), default="")
    datos_tecnicos: Mapped[dict] = mapped_column(JSON, default=dict)
    validacion_superficie: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    datos_bancarios: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    dictamen_juridico: Mapped[str] = mapped_column(String(20), default="")
    dictamen_tecnico: Mapped[str] = mapped_column(String(20), default="")
    revision_delegacion: Mapped[list] = mapped_column(JSON, default=list)
    revision_juridica: Mapped[list] = mapped_column(JSON, default=list)
    dictamen_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    dictamen_tecnico_version: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    informe_marca: Mapped[str] = mapped_column(String(20), default="")
    informe_correccion: Mapped[str] = mapped_column(Text, default="")
    aviso_termino: Mapped[date | None] = mapped_column(Date, nullable=True)
    cierre_tipo: Mapped[str] = mapped_column(String(20), default="")
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    modificado_en: Mapped[datetime | None] = mapped_column(DateTime)
    modificado_por: Mapped[int | None] = mapped_column(Integer)
    documentos: Mapped[list["DocumentoSolicitud"]] = relationship(back_populates="solicitud")
    personas: Mapped[list["PersonaSolicitud"]] = relationship(back_populates="solicitud")
    refrendos: Mapped[list["Refrendo"]] = relationship(back_populates="solicitud")
    resolucion: Mapped["ResolucionComite | None"] = relationship(
        back_populates="solicitud",
        uselist=False,
        primaryjoin="and_(Solicitud.id==ResolucionComite.solicitud_id, ResolucionComite.vigente==True)",
    )
    contrato: Mapped["ContratoExpediente | None"] = relationship(back_populates="solicitud", uselist=False)
    entregas: Mapped[list["EntregaAviso"]] = relationship(back_populates="solicitud")
    pedidos: Mapped[list["PedidoPago"]] = relationship(back_populates="solicitud")
    visitas: Mapped[list["VisitaSeguimiento"]] = relationship(back_populates="solicitud")
    reintegro: Mapped["ReintegroCaso | None"] = relationship(back_populates="solicitud", uselist=False)
    quejas: Mapped[list["Queja"]] = relationship(back_populates="solicitud")


class FirmaSolicitante(Base):
    __tablename__ = "firma_solicitante"

    cuenta_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    codigo: Mapped[str] = mapped_column(String(32), unique=True, nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class DocumentoSolicitud(Base):
    __tablename__ = "documento_solicitud"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("solicitud.id"), nullable=False)
    nombre: Mapped[str] = mapped_column(String(240), nullable=False)
    clase: Mapped[str] = mapped_column(String(40), default="pedido")
    titulo: Mapped[str] = mapped_column(String(240), default="")
    persona_id: Mapped[int | None] = mapped_column(Integer)
    subido_por: Mapped[int | None] = mapped_column(Integer)
    ruta: Mapped[str] = mapped_column(String(400), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    solicitud: Mapped[Solicitud] = relationship(back_populates="documentos")


class ResolucionComite(Base):
    __tablename__ = "resolucion_comite"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("solicitud.id"), nullable=False)
    documento_id: Mapped[int] = mapped_column(ForeignKey("documento_solicitud.id"), nullable=False, unique=True)
    vigente: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    resultado: Mapped[str] = mapped_column(String(24), nullable=False)
    sesion: Mapped[str] = mapped_column(String(120), nullable=False)
    acuerdo: Mapped[str] = mapped_column(String(120), nullable=False)
    fecha_resolucion: Mapped[date] = mapped_column(Date, nullable=False)
    motivo: Mapped[str] = mapped_column(Text, nullable=False)
    observaciones: Mapped[str] = mapped_column(Text, default="", nullable=False)
    usuario_id: Mapped[int] = mapped_column(Integer, nullable=False)
    # Proyección del acto propiedad de Dictaminación. Nulo en el histórico anterior.
    acto_id: Mapped[int | None] = mapped_column(Integer, unique=True)
    version_acto: Mapped[int] = mapped_column(Integer, default=0, server_default="0", nullable=False)
    origen_acto: Mapped[str] = mapped_column(String(20), default="", server_default="", nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    solicitud: Mapped[Solicitud] = relationship(back_populates="resolucion")


class ContratoExpediente(Base):
    __tablename__ = "contrato_expediente"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("solicitud.id"), nullable=False, unique=True)
    documento_id: Mapped[int] = mapped_column(ForeignKey("documento_solicitud.id"), nullable=False, unique=True)
    formalizado: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    clabe: Mapped[str] = mapped_column(String(18), default="")
    usuario_id: Mapped[int] = mapped_column(Integer, nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    solicitud: Mapped[Solicitud] = relationship(back_populates="contrato")
    compromisos: Mapped[list["Compromiso"]] = relationship(back_populates="contrato")


class Compromiso(Base):
    __tablename__ = "compromiso"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    contrato_id: Mapped[int] = mapped_column(ForeignKey("contrato_expediente.id"), nullable=False)
    orden: Mapped[int] = mapped_column(Integer, nullable=False)
    texto: Mapped[str] = mapped_column(String(240), nullable=False)
    marcado: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    documento_id: Mapped[int | None] = mapped_column(ForeignKey("documento_solicitud.id"))
    marcado_por: Mapped[int | None] = mapped_column(Integer)
    contrato: Mapped[ContratoExpediente] = relationship(back_populates="compromisos")


class EntregaAviso(Base):
    __tablename__ = "entrega_aviso"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("solicitud.id"), nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    tipo: Mapped[str] = mapped_column(String(120), nullable=False)
    monto: Mapped[str] = mapped_column(String(80), nullable=False)
    documento_id: Mapped[int] = mapped_column(ForeignKey("documento_solicitud.id"), nullable=False, unique=True)
    confirmada: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    usuario_id: Mapped[int] = mapped_column(Integer, nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    solicitud: Mapped[Solicitud] = relationship(back_populates="entregas")


class PedidoPago(Base):
    __tablename__ = "pedido_pago"
    __table_args__ = (UniqueConstraint("solicitud_id", "orden", name="uq_pedido_solicitud_orden"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("solicitud.id"), nullable=False)
    orden: Mapped[int] = mapped_column(Integer, nullable=False)
    porcentaje: Mapped[int] = mapped_column(Integer, nullable=False)
    monto: Mapped[str] = mapped_column(String(80), nullable=False)
    medio: Mapped[str] = mapped_column(String(32), nullable=False)
    estado: Mapped[str] = mapped_column(String(24), nullable=False)
    oficio_id: Mapped[int] = mapped_column(ForeignKey("documento_solicitud.id"), nullable=False)
    comprobante_id: Mapped[int | None] = mapped_column(ForeignKey("documento_solicitud.id"))
    fecha_aviso: Mapped[date | None] = mapped_column(Date)
    usuario_id: Mapped[int] = mapped_column(Integer, nullable=False)
    turno_usuario_id: Mapped[int | None] = mapped_column(Integer)
    aviso_usuario_id: Mapped[int | None] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    solicitud: Mapped[Solicitud] = relationship(back_populates="pedidos")


class VisitaSeguimiento(Base):
    __tablename__ = "visita_seguimiento"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("solicitud.id"), nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    documento_id: Mapped[int] = mapped_column(ForeignKey("documento_solicitud.id"), nullable=False, unique=True)
    cierre: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    resultado: Mapped[str] = mapped_column(String(24), default="", nullable=False)
    superficie_acreditada: Mapped[float | None] = mapped_column(Float)
    medicion: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    usuario_id: Mapped[int] = mapped_column(Integer, nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    solicitud: Mapped[Solicitud] = relationship(back_populates="visitas")


class ReintegroCaso(Base):
    __tablename__ = "reintegro_caso"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("solicitud.id"), nullable=False, unique=True)
    visita_id: Mapped[int] = mapped_column(ForeignKey("visita_seguimiento.id"), nullable=False)
    causa: Mapped[str] = mapped_column(String(32), nullable=False)
    superficie_acreditada: Mapped[float | None] = mapped_column(Float)
    monto: Mapped[str] = mapped_column(String(80), nullable=False)
    acuerdo: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    fecha_acuerdo: Mapped[date | None] = mapped_column(Date)
    acuerdo_usuario_id: Mapped[int | None] = mapped_column(Integer)
    banco: Mapped[str] = mapped_column(String(80), default="", nullable=False)
    clabe: Mapped[str] = mapped_column(String(18), default="", nullable=False)
    aviso_en: Mapped[date | None] = mapped_column(Date)
    aviso_usuario_id: Mapped[int | None] = mapped_column(Integer)
    deposito_en: Mapped[date | None] = mapped_column(Date)
    deposito_usuario_id: Mapped[int | None] = mapped_column(Integer)
    usuario_id: Mapped[int] = mapped_column(Integer, nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    solicitud: Mapped[Solicitud] = relationship(back_populates="reintegro")


class PersonaSolicitud(Base):
    __tablename__ = "persona_solicitud"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("solicitud.id"), nullable=False)
    papel: Mapped[str] = mapped_column(String(32), nullable=False)
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    cargo: Mapped[str] = mapped_column(String(80), default="")
    primer_apellido: Mapped[str] = mapped_column(String(80), default="")
    segundo_apellido: Mapped[str] = mapped_column(String(80), default="")
    fecha_nacimiento: Mapped[date | None] = mapped_column(Date)
    sexo: Mapped[str] = mapped_column(String(20), default="")
    estado_civil: Mapped[str] = mapped_column(String(40), default="")
    grado_estudios: Mapped[str] = mapped_column(String(80), default="")
    tipo_identificacion: Mapped[str] = mapped_column(String(20), default="")
    folio_identificacion: Mapped[str] = mapped_column(String(40), default="")
    nacionalidad: Mapped[str] = mapped_column(String(80), default="")
    entidad_nacimiento: Mapped[str] = mapped_column(String(80), default="")
    curp: Mapped[str] = mapped_column(String(18), default="")
    telefono_fijo: Mapped[str] = mapped_column(String(20), default="")
    celular: Mapped[str] = mapped_column(String(20), default="")
    correo: Mapped[str] = mapped_column(String(200), default="")
    red_social: Mapped[str] = mapped_column(String(120), default="")
    calle: Mapped[str] = mapped_column(String(160), default="")
    numero_exterior: Mapped[str] = mapped_column(String(20), default="")
    numero_interior: Mapped[str] = mapped_column(String(20), default="")
    entre_calles: Mapped[str] = mapped_column(String(160), default="")
    y_calle: Mapped[str] = mapped_column(String(160), default="")
    referencia_domicilio: Mapped[str] = mapped_column(String(160), default="")
    colonia: Mapped[str] = mapped_column(String(120), default="")
    localidad_domicilio: Mapped[str] = mapped_column(String(120), default="")
    municipio_domicilio: Mapped[str] = mapped_column(String(120), default="")
    entidad_domicilio: Mapped[str] = mapped_column(String(80), default="")
    codigo_postal: Mapped[str] = mapped_column(String(10), default="")
    sin_domicilio: Mapped[bool] = mapped_column(Boolean, default=False)
    solicitud: Mapped[Solicitud] = relationship(back_populates="personas")


class Refrendo(Base):
    __tablename__ = "refrendo"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("solicitud.id"), nullable=False)
    anio: Mapped[int] = mapped_column(Integer, nullable=False)
    folio: Mapped[str] = mapped_column(String(40), default="")
    solicitud: Mapped[Solicitud] = relationship(back_populates="refrendos")


class Queja(Base):
    __tablename__ = "queja"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("solicitud.id"), nullable=False)
    cuenta_id: Mapped[int] = mapped_column(Integer, nullable=False)
    texto: Mapped[str] = mapped_column(Text, nullable=False)
    respuesta: Mapped[str] = mapped_column(Text, default="")
    usuario_id: Mapped[int | None] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    respondido_en: Mapped[datetime | None] = mapped_column(DateTime)
    solicitud: Mapped[Solicitud] = relationship(back_populates="quejas")


class MovimientoPresupuesto(Base):
    __tablename__ = "movimiento_presupuesto"
    __table_args__ = (
        # Una sola bolsa asignada por programa y ejercicio. Los registros sin
        # ejercicio clasificado conservan una sola bolsa por programa.
        Index(
            "uq_bolsa_asignada_ejercicio", "programa", "ejercicio", unique=True,
            postgresql_where=text("tipo = 'bolsa_asignada' AND ejercicio IS NOT NULL"),
            sqlite_where=text("tipo = 'bolsa_asignada' AND ejercicio IS NOT NULL"),
        ),
        Index(
            "uq_bolsa_asignada_sin_ejercicio", "programa", unique=True,
            postgresql_where=text("tipo = 'bolsa_asignada' AND ejercicio IS NULL"),
            sqlite_where=text("tipo = 'bolsa_asignada' AND ejercicio IS NULL"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    programa: Mapped[str] = mapped_column(String(8), nullable=False)
    ejercicio: Mapped[int | None] = mapped_column(Integer, index=True)
    tipo: Mapped[str] = mapped_column(String(32), nullable=False)
    monto: Mapped[int] = mapped_column(Integer, nullable=False)
    fuente: Mapped[str] = mapped_column(String(20), default="", server_default="", nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    motivo: Mapped[str] = mapped_column(Text, default="", nullable=False)
    acuerdo: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    origen: Mapped[str] = mapped_column(String(40), default="", nullable=False)
    sesion: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    detalle: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    operacion_id: Mapped[str | None] = mapped_column(String(64), unique=True)
    usuario_id: Mapped[int] = mapped_column(Integer, nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class MovimientoPresupuestoRevision(Base):
    """Registros del libro que la migración no pudo clasificar en un ejercicio."""

    __tablename__ = "movimiento_presupuesto_revision"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    movimiento_id: Mapped[int] = mapped_column(ForeignKey("movimiento_presupuesto.id"), nullable=False, unique=True)
    motivo: Mapped[str] = mapped_column(String(240), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class ArchivoGuardado(Base):
    __tablename__ = "archivo_guardado"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int | None] = mapped_column(Integer)
    tipo: Mapped[str] = mapped_column(String(40), nullable=False)
    nombre: Mapped[str] = mapped_column(String(240), nullable=False)
    ruta: Mapped[str] = mapped_column(String(400), nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class PublicacionOperacion(Base):
    """Respuesta confirmada de una publicación, para reintentos idempotentes."""

    __tablename__ = "publicacion_operacion"

    operacion_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    respuesta: Mapped[str] = mapped_column(Text, nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class DictamenJuridicoProyeccion(Base):
    """Materialización idempotente del acto jurídico propiedad de Dictaminación.

    Expediente conserva los documentos y esta proyección de lectura. No decide la
    marca ni el estado: solo aplica el acto confirmado y permite su reversión.
    """

    __tablename__ = "dictamen_juridico_proyeccion"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("solicitud.id"), nullable=False)
    operacion_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    marca: Mapped[str] = mapped_column(String(20), nullable=False)
    estado: Mapped[str] = mapped_column(String(32), nullable=False)
    revision: Mapped[list] = mapped_column(JSON, default=list)
    criterio: Mapped[str] = mapped_column(Text, default="")
    emisor: Mapped[str] = mapped_column(String(200), default="")
    documento_id: Mapped[int | None] = mapped_column(Integer)
    documento_ruta: Mapped[str] = mapped_column(String(240), default="")
    documento_huella: Mapped[str] = mapped_column(String(64), default="")
    estado_previo: Mapped[str] = mapped_column(String(32), default="")
    dictamen_previo: Mapped[str] = mapped_column(String(20), default="")
    revision_previa: Mapped[list] = mapped_column(JSON, default=list)
    criterio_previo: Mapped[str] = mapped_column(Text, default="")
    emisor_previo: Mapped[str] = mapped_column(String(200), default="")
    documento_previo: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    aplicado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    revertido_en: Mapped[datetime | None] = mapped_column(DateTime)
    reversion_operacion_id: Mapped[str | None] = mapped_column(String(64), unique=True)


class DictamenTecnicoProyeccion(Base):
    """Materialización idempotente del acto técnico propiedad de Dictaminación."""

    __tablename__ = "dictamen_tecnico_proyeccion"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(ForeignKey("solicitud.id"), nullable=False)
    operacion_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    marca: Mapped[str] = mapped_column(String(20), nullable=False)
    estado: Mapped[str] = mapped_column(String(32), nullable=False)
    gabinete: Mapped[dict] = mapped_column(JSON, default=dict)
    superficie: Mapped[str] = mapped_column(String(80), default="")
    justificacion: Mapped[str] = mapped_column(Text, default="")
    fundamentacion: Mapped[str] = mapped_column(Text, default="")
    excepciones: Mapped[str] = mapped_column(Text, default="")
    emisor: Mapped[str] = mapped_column(String(200), default="")
    responsable_id: Mapped[int] = mapped_column(Integer, default=0)
    documento_id: Mapped[int | None] = mapped_column(Integer)
    documento_ruta: Mapped[str] = mapped_column(String(240), default="")
    documento_huella: Mapped[str] = mapped_column(String(64), default="")
    estado_previo: Mapped[str] = mapped_column(String(32), default="")
    dictamen_previo: Mapped[str] = mapped_column(String(20), default="")
    validacion_previa: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    documento_previo: Mapped[list | None] = mapped_column(JSON, nullable=True)
    aplicado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    revertido_en: Mapped[datetime | None] = mapped_column(DateTime)
    reversion_operacion_id: Mapped[str | None] = mapped_column(String(64), unique=True)
