from datetime import date, datetime

from sqlalchemy import Date, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.infraestructura.base_datos import Base

TIPOS_ANEXO = {"material", "resultado"}


class Convocatoria(Base):
    __tablename__ = "convocatoria"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    titulo: Mapped[str] = mapped_column(String(240), nullable=False)
    texto: Mapped[str] = mapped_column(Text, default="")
    vigencia_inicio: Mapped[date] = mapped_column(Date, nullable=False)
    vigencia_fin: Mapped[date] = mapped_column(Date, nullable=False)
    tipo: Mapped[str] = mapped_column(String(20), default="individual")
    estado: Mapped[str] = mapped_column(String(20), default="borrador")
    ruta_pdf: Mapped[str] = mapped_column(String(400), default="")
    ruta_reglas: Mapped[str] = mapped_column(String(400), default="")
    creado_por: Mapped[int | None] = mapped_column(Integer)
    modificado_por: Mapped[int | None] = mapped_column(Integer)
    modificado_en: Mapped[datetime | None] = mapped_column(DateTime)
    creado_en: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    programas: Mapped[list["ConvocatoriaPrograma"]] = relationship(
        back_populates="convocatoria", cascade="all, delete-orphan"
    )
    documentos: Mapped[list["DocumentoPedido"]] = relationship(
        back_populates="convocatoria", cascade="all, delete-orphan"
    )
    anexos: Mapped[list["Anexo"]] = relationship(back_populates="convocatoria", cascade="all, delete-orphan")


class ConvocatoriaPrograma(Base):
    __tablename__ = "convocatoria_programa"
    # La migración 20261212_0009 retiró uq_programa_una_convocatoria de la base
    # para admitir convocatorias históricas. Se conserva en el ORM y en la
    # validación de la aplicación hasta que se defina la regla por ejercicio
    # (auditoría 10, EXT-01). No eliminarla sin esa decisión.
    __table_args__ = (
        UniqueConstraint("convocatoria_id", "programa"),
        UniqueConstraint("programa", name="uq_programa_una_convocatoria"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    convocatoria_id: Mapped[int] = mapped_column(ForeignKey("convocatoria.id"), nullable=False)
    programa: Mapped[str] = mapped_column(String(8), nullable=False)
    convocatoria: Mapped[Convocatoria] = relationship(back_populates="programas")


class DocumentoPedido(Base):
    __tablename__ = "documento_pedido"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    convocatoria_id: Mapped[int] = mapped_column(ForeignKey("convocatoria.id"), nullable=False)
    nombre: Mapped[str] = mapped_column(String(240), nullable=False)
    convocatoria: Mapped[Convocatoria] = relationship(back_populates="documentos")


class Anexo(Base):
    __tablename__ = "anexo"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    convocatoria_id: Mapped[int] = mapped_column(ForeignKey("convocatoria.id"), nullable=False)
    nombre: Mapped[str] = mapped_column(String(240), nullable=False)
    tipo: Mapped[str] = mapped_column(String(20), nullable=False)
    origen: Mapped[str] = mapped_column(String(20), nullable=False, default="convocatorias", server_default="convocatorias")
    programa: Mapped[str | None] = mapped_column(String(8))
    ruta: Mapped[str] = mapped_column(String(400), nullable=False)
    convocatoria: Mapped[Convocatoria] = relationship(back_populates="anexos")
