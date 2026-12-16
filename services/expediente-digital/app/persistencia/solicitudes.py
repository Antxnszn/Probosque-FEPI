"""Consultas compartidas y relaciones del agregado, sin comprobaciones de rol."""

from sqlalchemy import select
from sqlalchemy.orm import Session, load_only, selectinload

from app.modelos import ContratoExpediente, Solicitud

CARGA_SOLICITUD = (
    selectinload(Solicitud.personas),
    selectinload(Solicitud.documentos),
    selectinload(Solicitud.refrendos),
    selectinload(Solicitud.resolucion),
    selectinload(Solicitud.contrato).selectinload(ContratoExpediente.compromisos),
    selectinload(Solicitud.entregas),
    selectinload(Solicitud.quejas),
)
CARGA = (
    *CARGA_SOLICITUD,
    selectinload(Solicitud.visitas),
    selectinload(Solicitud.reintegro),
    selectinload(Solicitud.pedidos),
)


def fila_de(db: Session, solicitud_id: int, *, bloquear: bool = False) -> Solicitud | None:
    consulta = select(Solicitud).options(*CARGA).where(Solicitud.id == solicitud_id)
    if bloquear:
        consulta = consulta.with_for_update()
    return db.scalar(consulta)


def carga(db: Session, solicitud_id: int, *, bloquear: bool = False) -> Solicitud | None:
    consulta = select(Solicitud).options(*CARGA_SOLICITUD).where(Solicitud.id == solicitud_id)
    if bloquear:
        consulta = consulta.with_for_update()
    return db.scalar(consulta)


def expedientes(db: Session) -> list[Solicitud]:
    return list(db.scalars(select(Solicitud).options(*CARGA_SOLICITUD).order_by(Solicitud.id.desc())))


def para_propuesta(db: Session, convocatoria_id: int | None) -> list[Solicitud]:
    """Una proyección sin documentos, datos bancarios ni personas."""
    consulta = select(Solicitud).options(
        load_only(
            Solicitud.id, Solicitud.programa, Solicitud.estado, Solicitud.folio, Solicitud.nombre_predio,
            Solicitud.municipio, Solicitud.delegacion, Solicitud.grupo, Solicitud.tiene_certificado,
            Solicitud.dictamen_juridico, Solicitud.dictamen_tecnico, Solicitud.datos_tecnicos,
            Solicitud.validacion_superficie, Solicitud.informe_visita, Solicitud.entregado_en,
            Solicitud.creado_en,
        ),
        selectinload(Solicitud.resolucion),
    ).order_by(Solicitud.id.desc())
    if convocatoria_id is not None:
        consulta = consulta.where(Solicitud.convocatoria_id == convocatoria_id)
    return list(db.scalars(consulta))



def para_parametros(db: Session, solicitud_id: int) -> Solicitud | None:
    """Solo los campos necesarios para autorizar la lectura y preparar las mediciones."""
    return db.scalar(select(Solicitud).options(
        load_only(Solicitud.id, Solicitud.cuenta_id, Solicitud.delegacion, Solicitud.estado,
                  Solicitud.tipo, Solicitud.programa, Solicitud.tiene_certificado, Solicitud.datos_tecnicos),
    ).where(Solicitud.id == solicitud_id))
