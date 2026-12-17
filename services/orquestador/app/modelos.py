from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text, text
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Cuenta(Base):
    __tablename__ = "cuenta"
    __table_args__ = (
        Index("ix_cuenta_correo_clase", "correo", "clase", unique=True),
        Index(
            "uq_cuenta_arranque", "puesto", unique=True,
            postgresql_where=text("clase = 'personal' AND puesto = 'super_admin'"),
            sqlite_where=text("clase = 'personal' AND puesto = 'super_admin'"),
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    clase: Mapped[str] = mapped_column(String(20), nullable=False)
    puesto: Mapped[str | None] = mapped_column(String(40))
    delegacion: Mapped[str | None] = mapped_column(String(80))
    nombre: Mapped[str] = mapped_column(String(200), nullable=False)
    correo: Mapped[str] = mapped_column(String(200), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(200), nullable=False)
    activo: Mapped[bool] = mapped_column(Boolean, default=True)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class Aviso(Base):
    __tablename__ = "aviso"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    cuenta_id: Mapped[int] = mapped_column(ForeignKey("cuenta.id"), nullable=False)
    texto: Mapped[str] = mapped_column(Text, nullable=False)
    leido: Mapped[bool] = mapped_column(Boolean, default=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class OperacionPublicacion(Base):
    """Estado persistente de la publicación de una lista entre dos servicios."""

    __tablename__ = "operacion_publicacion"

    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    huella: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    convocatoria_id: Mapped[int] = mapped_column(Integer, nullable=False)
    programa: Mapped[str] = mapped_column(String(8), nullable=False)
    estado: Mapped[str] = mapped_column(String(30), default="pendiente", nullable=False)
    cuerpo: Mapped[str] = mapped_column(Text, nullable=False)
    respuesta_expediente: Mapped[str] = mapped_column(Text, default="", nullable=False)
    respuesta: Mapped[str] = mapped_column(Text, default="", nullable=False)
    intentos: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, nullable=False)
    actualizado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
