"""Casos de uso del acto técnico: decisión, persistencia e importación."""

from sqlalchemy.orm import Session

from app.general.acto_tecnico import contexto, entrada, huella, validar
from app.infraestructura.persistencia import actos_tecnicos as persistencia
from app.programas.dictamen import dictamen_de


def _operacion(explicita: str, valor: str) -> str:
    return explicita[:64] if explicita else f"auto:{valor}"[:64]


def emitir(db: Session, *, datos_contexto: dict, datos_entrada: dict, actor: dict,
           operacion_id: str = "") -> dict:
    fila = contexto(datos_contexto)
    datos = entrada(datos_entrada)
    if operacion_id:
        previo = persistencia.repetir(db, operacion_id, solicitud_id=fila.solicitud_id, actor_id=actor["id"])
        if previo is not None:
            return previo
    final = validar(fila, datos, dictamen_de(fila.programa))
    valor = huella(fila, datos, actor["id"])
    return persistencia.emitir(
        db,
        solicitud_id=fila.solicitud_id,
        version=fila.version,
        datos={
            "programa": fila.programa,
            "marca": final.marca,
            "estado": final.estado,
            "gabinete": final.gabinete,
            "superficie": final.superficie or "",
            "justificacion": datos.justificacion.strip(),
            "fundamentacion": datos.fundamentacion.strip(),
            "excepciones": datos.excepciones.strip(),
            "emisor": datos.emisor.strip(),
        },
        previos={
            "estado_previo": fila.estado,
            "dictamen_previo": fila.dictamen,
            "datos_previos": {
                "validacion_superficie": datos_contexto.get("validacion_superficie") or {},
            },
        },
        actor_id=actor["id"],
        operacion_id=_operacion(operacion_id, valor),
        huella=valor,
    )


def consultar(db: Session, solicitud_id: int) -> dict | None:
    return persistencia.consultar(db, solicitud_id)


def registrar_documento(db: Session, solicitud_id: int, *, documento_id: int, ruta: str,
                        huella_documento: str, actor: dict, operacion_id: str) -> dict:
    return persistencia.registrar_documento(
        db, solicitud_id, operacion_id=operacion_id, documento_id=documento_id,
        ruta=ruta, huella=huella_documento, actor_id=actor["id"],
    )


def revertir(db: Session, solicitud_id: int, *, motivo: str, actor: dict, operacion_id: str = "") -> dict:
    from app.general.acto_juridico import huella_reversion

    actual = persistencia.consultar(db, solicitud_id)
    if actual is None:
        raise persistencia.Ausente("No existe dictamen técnico para la solicitud")
    valor = huella_reversion(solicitud_id, motivo, actor["id"])
    return persistencia.revertir(
        db, solicitud_id,
        operacion_id=operacion_id or f"auto:{valor}:{actual['version']}"[:64],
        motivo=motivo, actor_id=actor["id"], huella=valor, version=actual["version"],
    )


def exportar(db: Session) -> dict:
    registros = persistencia.exportar(db)
    return {"servicio": "dictaminacion", "acto": "tecnico", "total": len(registros), "registros": registros}


def importar(db: Session, registros: list[dict], *, lote: str, actor: dict) -> dict:
    return persistencia.importar(db, registros, lote=lote, actor_id=actor["id"])


def reconciliar(db: Session, registros: list[dict]) -> dict:
    return persistencia.reconciliar(db, registros)


def revertir_importacion(db: Session, lote: str, *, actor: dict, operacion_id: str) -> dict:
    return persistencia.revertir_importacion(
        db, lote, operacion_id=operacion_id or f"reversion-tecnico:{lote}", actor_id=actor["id"]
    )
