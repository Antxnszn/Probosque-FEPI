"""Consultas y escrituras del agregado convocatoria sobre su propia base."""

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.infraestructura.modelos import Convocatoria, ConvocatoriaPrograma, DocumentoPedido
from app.programas import ConvocatoriaInvalida


def _consulta():
    return select(Convocatoria).options(
        selectinload(Convocatoria.programas),
        selectinload(Convocatoria.documentos),
        selectinload(Convocatoria.anexos),
    )


def carga(db: Session, convocatoria_id: int) -> Convocatoria | None:
    return db.scalar(_consulta().where(Convocatoria.id == convocatoria_id))


def listar(db: Session) -> list[Convocatoria]:
    return list(db.scalars(_consulta().order_by(Convocatoria.id.desc())))


def programa_ocupado(db: Session, claves: list[str], excepto: int | None = None) -> str | None:
    if not claves:
        return None
    consulta = (
        select(ConvocatoriaPrograma.programa)
        .join(Convocatoria, Convocatoria.id == ConvocatoriaPrograma.convocatoria_id)
        .where(ConvocatoriaPrograma.programa.in_(claves), Convocatoria.estado != "historica")
    )
    if excepto is not None:
        consulta = consulta.where(ConvocatoriaPrograma.convocatoria_id != excepto)
    return db.scalar(consulta)


def confirmar(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConvocatoriaInvalida("Ese programa ya tiene una convocatoria") from None


def reemplazar_programas(db: Session, fila: Convocatoria, claves: list[str]) -> None:
    actuales = {anexo.programa for anexo in fila.anexos if anexo.programa}
    quitados = actuales - set(claves)
    if quitados:
        raise ConvocatoriaInvalida("Hay un anexo del programa que quieres quitar")
    for item in list(fila.programas):
        db.delete(item)
    db.flush()
    for clave in claves:
        db.add(ConvocatoriaPrograma(convocatoria_id=fila.id, programa=clave))


def reemplazar_documentos(db: Session, fila: Convocatoria, nombres: list[str]) -> None:
    for documento in list(fila.documentos):
        db.delete(documento)
    db.flush()
    vistos: list[str] = []
    for nombre in nombres:
        limpio = nombre.strip()
        if limpio and limpio not in vistos:
            vistos.append(limpio)
            db.add(DocumentoPedido(convocatoria_id=fila.id, nombre=limpio))
