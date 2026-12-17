"""Consultas compartidas y relaciones del agregado, sin comprobaciones de rol."""

import re
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session, load_only, selectinload

from app.infraestructura.modelos import ContratoExpediente, Solicitud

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


def marcar(fila: Solicitud, quien: dict) -> None:
    """Deja la huella del responsable en la fila que se está modificando."""
    fila.modificado_en = datetime.utcnow()
    fila.modificado_por = quien["id"] or None


CAMPOS_PERSONA = (
    "cargo",
    "primer_apellido",
    "segundo_apellido",
    "fecha_nacimiento",
    "sexo",
    "estado_civil",
    "grado_estudios",
    "folio_identificacion",
    "nacionalidad",
    "entidad_nacimiento",
    "curp",
    "telefono_fijo",
    "celular",
    "correo",
    "red_social",
    "calle",
    "numero_exterior",
    "numero_interior",
    "entre_calles",
    "y_calle",
    "referencia_domicilio",
    "colonia",
    "localidad_domicilio",
    "municipio_domicilio",
    "entidad_domicilio",
    "codigo_postal",
)


def siguiente_folio(db: Session, fila: Solicitud) -> str:
    programa = (fila.programa or "PROG").upper()
    encontrado = re.search(r"(20\d{2})", fila.prefolio or "")
    # Sin año en el prefolio se conserva el valor histórico 2026. No se usa el reloj
    # para elegir ejercicio (EXT-02).
    anio = encontrado.group(1) if encontrado else "2026"
    prefijo = f"{programa}-{anio}-"
    usados = db.scalars(select(Solicitud.folio).where(Solicitud.folio.like(f"{prefijo}%"))).all()
    mayor = 0
    for folio in usados:
        coincidencia = re.fullmatch(rf"{re.escape(prefijo)}(\d+)", folio or "")
        if coincidencia:
            mayor = max(mayor, int(coincidencia.group(1)))
    numero = mayor + 1
    while db.scalar(select(Solicitud.id).where(Solicitud.folio == f"{prefijo}{numero:04d}")) is not None:
        numero += 1
    return f"{prefijo}{numero:04d}"
