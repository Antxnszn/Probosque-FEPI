"""Casos de uso de las resoluciones del Comité: emisión, publicación e historial."""

import dataclasses

from sqlalchemy.orm import Session

from app.general.acto_juridico import Conflicto
from app.general.acto_resolucion import contexto, huella, huella_publicacion, huella_reversion
from app.general.acto_resolucion import validar as validar_acto
from app.general.dictamen import Ausente
from app.general.listas import Publicacion, publicar as decidir_publicacion
from app.infraestructura.persistencia import actos_resolucion as persistencia
from app.programas.comite import comite_de


def _operacion(explicita: str, valor: str) -> str:
    return (explicita or f"auto:{valor}")[:64]


def emitir(db: Session, *, datos: dict, actor: dict, operacion_id: str = "") -> dict:
    fila = contexto(datos)
    valor = huella(fila, actor["id"])
    previo = persistencia.repetir(db, operacion_id, solicitud_id=fila.solicitud_id, huella=valor) \
        if operacion_id else None
    if previo is not None:
        return previo
    validar_acto(fila)
    return persistencia.emitir(
        db,
        solicitud_id=fila.solicitud_id,
        programa=fila.programa,
        resultado=fila.resultado,
        sesion=fila.sesion,
        acuerdo=fila.acuerdo,
        fecha=fila.fecha,
        motivo=fila.motivo,
        observaciones=fila.observaciones,
        emisor=fila.emisor,
        actor_id=actor["id"],
        estado_previo=fila.estado,
        juridico=fila.juridico,
        tecnico=fila.tecnico,
        version_esperada=fila.version,
        operacion_id=_operacion(operacion_id, valor),
        huella=valor,
    )


def publicar(db: Session, *, cuerpo: Publicacion, actor: dict, operacion_id: str = "") -> dict:
    decisiones = decidir_publicacion(cuerpo, comite_de(cuerpo.programa))
    datos = dataclasses.asdict(cuerpo)
    valor = huella_publicacion(datos)
    return persistencia.publicar(
        db,
        cuerpo=datos,
        decisiones=decisiones,
        actor_id=actor["id"],
        operacion_id=_operacion(operacion_id, valor),
        huella=valor,
    )


def consultar(db: Session, solicitud_id: int) -> dict | None:
    return persistencia.consultar(db, solicitud_id)


def historial(db: Session, solicitud_id: int) -> list[dict]:
    return persistencia.historial(db, solicitud_id)


def revertir(db: Session, solicitud_id: int, *, motivo: str, actor: dict, operacion_id: str = "") -> dict:
    previo = persistencia.repetir(db, operacion_id, solicitud_id=solicitud_id) if operacion_id else None
    if previo is not None:
        if previo.get("motivo_reversion") != motivo:
            raise Conflicto("La operación ya se registró con otro contenido")
        return previo
    actual = persistencia.consultar(db, solicitud_id)
    if actual is None:
        raise Ausente("No existe la resolución vigente")
    valor = huella_reversion(solicitud_id, motivo, actor["id"], actual["version"])
    return persistencia.revertir(
        db, solicitud_id, motivo=motivo, actor_id=actor["id"], huella=valor, version=actual["version"],
        operacion_id=_operacion(operacion_id, valor),
    )


def exportar(db: Session) -> dict:
    registros = persistencia.exportar(db)
    return {"servicio": "dictaminacion", "acto": "resolucion-comite", "total": len(registros),
            "registros": registros}


def importar(db: Session, registros: list[dict], *, lote: str, actor: dict) -> dict:
    return persistencia.importar(db, registros, lote=lote, actor_id=actor["id"])


def reconciliar(db: Session, registros: list[dict]) -> dict:
    return persistencia.reconciliar(db, registros)


def revertir_importacion(db: Session, lote: str, *, actor: dict, operacion_id: str) -> dict:
    return persistencia.revertir_importacion(
        db, lote, operacion_id=operacion_id or f"reversion-resolucion:{lote}", actor_id=actor["id"]
    )
