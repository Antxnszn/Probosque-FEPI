from datetime import date, datetime

from sqlalchemy import JSON, Boolean, Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.infraestructura.base_datos import Base


class DictamenJuridico(Base):
    """Acto jurídico vigente por solicitud. Es la fuente de verdad del dictamen."""

    __tablename__ = "dictamen_juridico"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    cuenta_id: Mapped[int] = mapped_column(Integer, nullable=False)
    procede: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    texto: Mapped[str] = mapped_column(Text, default="")
    archivo_id: Mapped[int | None] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    # Datos del acto transferido desde Expediente.
    programa: Mapped[str | None] = mapped_column(String(8))
    marca: Mapped[str | None] = mapped_column(String(20))
    estado: Mapped[str | None] = mapped_column(String(32))
    criterio: Mapped[str | None] = mapped_column(Text)
    revision: Mapped[list | None] = mapped_column(JSON)
    emisor: Mapped[str | None] = mapped_column(String(200))
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    estado_previo: Mapped[str | None] = mapped_column(String(32))
    dictamen_previo: Mapped[str | None] = mapped_column(String(20))
    revision_previa: Mapped[list | None] = mapped_column(JSON)
    documento_estado: Mapped[str | None] = mapped_column(String(20))
    documento_id: Mapped[int | None] = mapped_column(Integer)
    documento_ruta: Mapped[str | None] = mapped_column(String(240))
    documento_huella: Mapped[str | None] = mapped_column(String(64))
    origen: Mapped[str | None] = mapped_column(String(20))
    revertido_en: Mapped[datetime | None] = mapped_column(DateTime)
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime)


class EventoDictamenJuridico(Base):
    """Bitácora idempotente de emisiones, reversiones, importaciones y documentos."""

    __tablename__ = "dictamen_juridico_evento"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dictamen_id: Mapped[int] = mapped_column(ForeignKey("dictamen_juridico.id"), nullable=False)
    solicitud_id: Mapped[int] = mapped_column(Integer, nullable=False)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    operacion_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    huella: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    actor_id: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    datos: Mapped[dict | None] = mapped_column(JSON)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class DictamenTecnico(Base):
    """Acto técnico vigente por solicitud. La decisión es de Dictaminación."""

    __tablename__ = "dictamen_tecnico"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(Integer, nullable=False, unique=True)
    cuenta_id: Mapped[int] = mapped_column(Integer, nullable=False)
    procede: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    texto: Mapped[str] = mapped_column(Text, default="")
    archivo_id: Mapped[int | None] = mapped_column(Integer)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    programa: Mapped[str | None] = mapped_column(String(8))
    marca: Mapped[str | None] = mapped_column(String(20))
    estado: Mapped[str | None] = mapped_column(String(32))
    gabinete: Mapped[dict | None] = mapped_column(JSON)
    superficie: Mapped[str | None] = mapped_column(String(80))
    justificacion: Mapped[str | None] = mapped_column(Text)
    fundamentacion: Mapped[str | None] = mapped_column(Text)
    excepciones: Mapped[str | None] = mapped_column(Text)
    emisor: Mapped[str | None] = mapped_column(String(200))
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    estado_previo: Mapped[str | None] = mapped_column(String(32))
    dictamen_previo: Mapped[str | None] = mapped_column(String(20))
    datos_previos: Mapped[dict | None] = mapped_column(JSON)
    documento_estado: Mapped[str | None] = mapped_column(String(20))
    documento_id: Mapped[int | None] = mapped_column(Integer)
    documento_ruta: Mapped[str | None] = mapped_column(String(240))
    documento_huella: Mapped[str | None] = mapped_column(String(64))
    origen: Mapped[str | None] = mapped_column(String(20))
    revertido_en: Mapped[datetime | None] = mapped_column(DateTime)
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime)


class EventoDictamenTecnico(Base):
    """Bitácora idempotente del acto técnico."""

    __tablename__ = "dictamen_tecnico_evento"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dictamen_id: Mapped[int] = mapped_column(ForeignKey("dictamen_tecnico.id"), nullable=False)
    solicitud_id: Mapped[int] = mapped_column(Integer, nullable=False)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    operacion_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    huella: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    actor_id: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    datos: Mapped[dict | None] = mapped_column(JSON)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Resolucion(Base):
    __tablename__ = "resolucion"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(Integer, nullable=False)
    cuenta_id: Mapped[int] = mapped_column(Integer, nullable=False)
    programa: Mapped[str] = mapped_column(String(8), default="")
    resultado: Mapped[str] = mapped_column(String(20), nullable=False)
    texto: Mapped[str] = mapped_column(Text, default="")
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class SesionComite(Base):
    """Acta de sesión del Comité: asistencia, votación y acuerdo."""

    __tablename__ = "sesion_comite"
    __table_args__ = (UniqueConstraint("programa", "sesion", "acuerdo", name="uq_sesion_comite_acta"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    programa: Mapped[str] = mapped_column(String(8), nullable=False)
    sesion: Mapped[str] = mapped_column(String(120), nullable=False)
    acuerdo: Mapped[str] = mapped_column(String(120), nullable=False)
    fecha: Mapped[str] = mapped_column(String(40), nullable=False)
    asientos: Mapped[list | None] = mapped_column(JSON)
    evaluacion: Mapped[dict | None] = mapped_column(JSON)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    revertido_en: Mapped[datetime | None] = mapped_column(DateTime)
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class EventoSesionComite(Base):
    """Bitácora idempotente del acta de sesión."""

    __tablename__ = "sesion_comite_evento"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    sesion_id: Mapped[int] = mapped_column(ForeignKey("sesion_comite.id"), nullable=False)
    programa: Mapped[str] = mapped_column(String(8), nullable=False, default="")
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    operacion_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    huella: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    actor_id: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    datos: Mapped[dict | None] = mapped_column(JSON)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ResolucionComite(Base):
    """Acto de resolución del Comité. Dictaminación es su propietario.

    Cada fila es un acto; el vigente por solicitud se marca con ``vigente``.
    El historial no se borra: una nueva publicación desmarca el anterior.
    """

    __tablename__ = "resolucion_comite"
    __table_args__ = (UniqueConstraint("solicitud_id", "sesion", "acuerdo", name="uq_resolucion_comite_acto"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    programa: Mapped[str] = mapped_column(String(8), nullable=False)
    resultado: Mapped[str] = mapped_column(String(24), nullable=False)
    sesion: Mapped[str] = mapped_column(String(120), nullable=False)
    acuerdo: Mapped[str] = mapped_column(String(120), nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    motivo: Mapped[str] = mapped_column(Text, default="", nullable=False)
    observaciones: Mapped[str] = mapped_column(Text, default="", nullable=False)
    emisor: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    actor_id: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    vigente: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    estado_previo: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    dictamen_juridico: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    dictamen_tecnico: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    origen: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    revertido_en: Mapped[datetime | None] = mapped_column(DateTime)
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class EventoResolucionComite(Base):
    """Bitácora idempotente de emisiones, reversiones e importaciones."""

    __tablename__ = "resolucion_comite_evento"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    resolucion_id: Mapped[int] = mapped_column(ForeignKey("resolucion_comite.id"), nullable=False)
    solicitud_id: Mapped[int] = mapped_column(Integer, nullable=False)
    tipo: Mapped[str] = mapped_column(String(24), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    operacion_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    huella: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    actor_id: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    datos: Mapped[dict | None] = mapped_column(JSON)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class PublicacionResolucion(Base):
    """Respuesta confirmada de una publicación completa, para reintentos."""

    __tablename__ = "publicacion_resolucion"

    operacion_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    huella: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    programa: Mapped[str] = mapped_column(String(8), nullable=False, default="")
    sesion: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    acuerdo: Mapped[str] = mapped_column(String(120), nullable=False, default="")
    respuesta: Mapped[str] = mapped_column(Text, nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class VerificacionComision(Base):
    """Acto de la Comisión de Verificación Técnica del FIPASAHEM (PSAHEM).

    El Reglamento Interno (artículos 31 a 34) le da la vigilancia y supervisión
    en campo, la verificación del Anexo Técnico y el aval del puntaje obtenido.
    No fija quórum ni votación: no se modelan.
    """

    __tablename__ = "verificacion_comision"
    __table_args__ = (UniqueConstraint("solicitud_id", "visita", "acuerdo", name="uq_verificacion_comision_acto"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    solicitud_id: Mapped[int] = mapped_column(Integer, nullable=False, index=True)
    programa: Mapped[str] = mapped_column(String(8), nullable=False)
    visita: Mapped[str] = mapped_column(String(120), nullable=False)
    acuerdo: Mapped[str] = mapped_column(String(120), nullable=False)
    fecha: Mapped[date] = mapped_column(Date, nullable=False)
    puntaje: Mapped[int] = mapped_column(Integer, nullable=False)
    aval: Mapped[bool] = mapped_column(Boolean, nullable=False)
    integrantes: Mapped[list | None] = mapped_column(JSON)
    anexo: Mapped[dict | None] = mapped_column(JSON)
    observaciones: Mapped[str] = mapped_column(Text, default="", nullable=False)
    irregularidades: Mapped[list | None] = mapped_column(JSON)
    referencia_documental: Mapped[str] = mapped_column(String(240), default="", nullable=False)
    emisor: Mapped[str] = mapped_column(String(200), default="", nullable=False)
    actor_id: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    version: Mapped[int] = mapped_column(Integer, nullable=False, default=1)
    vigente: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    estado_previo: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    dictamen_juridico: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    dictamen_tecnico: Mapped[str] = mapped_column(String(20), default="", nullable=False)
    puntaje_tecnico: Mapped[int | None] = mapped_column(Integer)
    revertido_en: Mapped[datetime | None] = mapped_column(DateTime)
    actualizado_en: Mapped[datetime | None] = mapped_column(DateTime)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)


class EventoVerificacionComision(Base):
    """Bitácora idempotente de la verificación de la Comisión."""

    __tablename__ = "verificacion_comision_evento"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    verificacion_id: Mapped[int] = mapped_column(ForeignKey("verificacion_comision.id"), nullable=False)
    solicitud_id: Mapped[int] = mapped_column(Integer, nullable=False)
    tipo: Mapped[str] = mapped_column(String(24), nullable=False)
    version: Mapped[int] = mapped_column(Integer, nullable=False)
    operacion_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    huella: Mapped[str] = mapped_column(String(64), nullable=False, default="")
    actor_id: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    datos: Mapped[dict | None] = mapped_column(JSON)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
