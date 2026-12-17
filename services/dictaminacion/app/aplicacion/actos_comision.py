"""Casos de uso de la Comisión de Verificación Técnica del FIPASAHEM."""

import dataclasses

from sqlalchemy.orm import Session

from app.general.acto_juridico import Conflicto
from app.general.comision import contexto, huella, huella_reversion
from app.general.comision import validar as validar_acto
from app.infraestructura.persistencia import actos_comision as persistencia
from app.programas.comision import comision_de


def _operacion(explicita: str, valor: str) -> str:
    return (explicita or f"auto:{valor}")[:64]


def integracion(programa: str) -> dict:
    politica = comision_de((programa or "").strip().upper())
    return {
        "programa": (programa or "").strip().upper(),
        "asientos": [{"id": clave, "nombre": titulo} for clave, titulo in politica.asientos],
        "fundamento": politica.fundamento,
        "nota": politica.nota,
    }


def emitir(db: Session, *, datos: dict, actor: dict, operacion_id: str = "") -> dict:
    fila = contexto(datos)
    final = validar_acto(fila, comision_de(fila.programa))
    valor = huella(final, actor["id"])
    previo = persistencia.repetir(db, operacion_id, solicitud_id=fila.solicitud_id, huella=valor) \
        if operacion_id else None
    if previo is not None:
        return previo
    return persistencia.emitir(
        db, datos=dataclasses.asdict(final), actor_id=actor["id"],
        operacion_id=_operacion(operacion_id, valor), huella=valor,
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
        raise persistencia.Ausente("No existe la verificación vigente")
    valor = huella_reversion(solicitud_id, motivo, actor["id"], actual["version"])
    return persistencia.revertir(
        db, solicitud_id, motivo=motivo, actor_id=actor["id"], huella=valor, version=actual["version"],
        operacion_id=_operacion(operacion_id, f"{valor}:{actual['version']}"),
    )
