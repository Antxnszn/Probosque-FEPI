"""Casos de uso del reintegro cuando la visita de cierre acredita el incumplimiento.

Coordinan la decisión del servicio de Formalización, la persistencia del caso y
el movimiento del libro. No conocen HTTP: expresan rechazos con errores de dominio.
"""

from datetime import date

from sqlalchemy.orm import Session

from app.general.errores import Conflicto, DatoInvalido, NoEncontrado, SinPermiso
from app.general.periodo import BANCOS
from app.general.presupuesto import pesos_enteros
from app.general.reintegro import CAUSAS, entra_a_bolsa, pieza
from app.infraestructura.clientes.formalizacion import evaluar_visita
from app.infraestructura.modelos import ReintegroCaso, Solicitud, VisitaSeguimiento
from app.infraestructura.persistencia.presupuesto import registrar_movimiento
from app.infraestructura.persistencia.reintegro import con_reintegro
from app.infraestructura.persistencia.solicitudes import fila_de
from app.programas.periodo import periodo_de

SIN_PERMISO = "Este puesto no puede hacer esa operación"


def fecha(texto: str) -> date:
    try:
        valor = date.fromisoformat(texto)
    except ValueError:
        raise DatoInvalido("La fecha no es válida") from None
    if valor > date.today():
        raise DatoInvalido("La fecha no puede ser posterior a hoy")
    return valor


def caso(fila: Solicitud) -> ReintegroCaso:
    if fila.reintegro is None:
        raise NoEncontrado("La solicitud no existe")
    return fila.reintegro


def solicitud(db: Session, solicitud_id: int) -> Solicitud:
    fila = fila_de(db, solicitud_id)
    if fila is None:
        raise NoEncontrado("La solicitud no existe")
    return fila


def puede_operar_dinero(fila: Solicitud, quien: dict) -> bool:
    if fila.reintegro is None or fila.reintegro.fecha_acuerdo is None:
        return False
    return quien.get("puesto") == periodo_de(fila.programa).puesto_pago


def exigir_puesto_dinero(fila: Solicitud, quien: dict) -> None:
    if quien.get("clase") != "personal" or quien.get("puesto") != periodo_de(fila.programa).puesto_pago:
        raise SinPermiso(SIN_PERMISO)


def aplicar_resultado(
    fila: Solicitud,
    visita: VisitaSeguimiento,
    resultado: str,
    causa: str,
    superficie: str,
    db: Session,
    quien: dict,
) -> None:
    decision = evaluar_visita(fila, resultado, causa, superficie)
    for otra in fila.visitas:
        otra.cierre = otra.id == visita.id and decision.resultado != "incumplimiento"
        otra.resultado = decision.resultado if otra.id == visita.id else ""
    if decision.resultado != "cumplio":
        visita.superficie_acreditada = decision.acreditada
    if decision.reintegro is not None:
        db.add(
            ReintegroCaso(
                solicitud_id=fila.id,
                visita_id=visita.id,
                causa=causa,
                superficie_acreditada=decision.acreditada,
                monto=f"{decision.reintegro:.2f}",
                usuario_id=quien["id"],
            )
        )


def bandeja_comite(db: Session) -> list[dict]:
    return [pieza(fila.reintegro, fila) for fila in con_reintegro(db)]


def detalle_comite(db: Session, solicitud_id: int) -> dict:
    fila = solicitud(db, solicitud_id)
    return pieza(caso(fila), fila)


def registrar_acuerdo(db: Session, solicitud_id: int, acuerdo: str, fecha_texto: str, usuario_id: int) -> dict:
    fila = solicitud(db, solicitud_id)
    actual = caso(fila)
    if actual.fecha_acuerdo:
        raise Conflicto("El acuerdo ya está registrado")
    texto = " ".join(acuerdo.split())
    if not texto or len(texto) > 120:
        raise DatoInvalido("El número de acuerdo no es válido")
    actual.acuerdo = texto
    actual.fecha_acuerdo = fecha(fecha_texto)
    actual.acuerdo_usuario_id = usuario_id
    db.commit()
    return pieza(actual, fila)


def bandeja_finanzas(db: Session, quien: dict) -> list[dict]:
    return [pieza(fila.reintegro, fila) for fila in con_reintegro(db) if puede_operar_dinero(fila, quien)]


def detalle_finanzas(db: Session, solicitud_id: int, quien: dict) -> dict:
    fila = fila_de(db, solicitud_id)
    if fila is None or not puede_operar_dinero(fila, quien):
        raise NoEncontrado("La solicitud no existe")
    return pieza(caso(fila), fila)


def registrar_cuenta(db: Session, solicitud_id: int, banco: str, clabe: str, quien: dict) -> dict:
    fila = solicitud(db, solicitud_id)
    exigir_puesto_dinero(fila, quien)
    actual = caso(fila)
    if actual.fecha_acuerdo is None:
        raise DatoInvalido("El acuerdo de la instancia normativa todavía no está")
    if actual.aviso_en:
        raise Conflicto("El aviso de reintegro ya está registrado")
    if banco not in BANCOS:
        raise DatoInvalido("El banco no está en la lista")
    digitos = "".join(caracter for caracter in clabe if caracter.isdigit())
    if len(digitos) != 18:
        raise DatoInvalido("La CLABE tiene 18 dígitos")
    actual.banco = banco
    actual.clabe = digitos
    actual.aviso_en = date.today()
    actual.aviso_usuario_id = quien["id"]
    db.commit()
    return pieza(actual, fila)


def registrar_deposito(db: Session, solicitud_id: int, quien: dict, ejercicio: int | None = None) -> dict:
    from sqlalchemy import select

    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update())
    fila = solicitud(db, solicitud_id)
    exigir_puesto_dinero(fila, quien)
    actual = caso(fila)
    if actual.aviso_en is None:
        raise DatoInvalido("El aviso de reintegro todavía no está")
    if actual.deposito_en:
        raise Conflicto("El depósito ya está registrado")
    if not entra_a_bolsa(fila.programa, actual.monto):
        raise DatoInvalido("El reintegro en especie no se suma a la bolsa de dinero")
    monto = pesos_enteros(actual.monto)
    actual.deposito_en = date.today()
    actual.deposito_usuario_id = quien["id"]
    motivo = f"Reintegro de {fila.folio or fila.nombre_solicitante}. {CAUSAS.get(actual.causa, actual.causa)}"
    if periodo_de(fila.programa).fiduciaria:
        motivo = f"Reintegro a la cuenta del fideicomiso. {motivo}"
    registrar_movimiento(
        db,
        fila.programa,
        actual.deposito_en,
        quien["id"],
        tipo="reintegro",
        monto=monto,
        motivo=motivo,
        acuerdo=actual.acuerdo,
        # El ejercicio se pide en la operación. Si falta, se usa el año del aviso
        # ya registrado en el expediente, nunca el reloj del servidor.
        ejercicio=ejercicio or actual.aviso_en.year,
    )
    db.commit()
    return pieza(actual, fila)


def bandeja_juridica(db: Session) -> list[dict]:
    return [
        pieza(fila.reintegro, fila)
        for fila in con_reintegro(db)
        if fila.reintegro.aviso_en and fila.reintegro.deposito_en is None
    ]


def detalle_juridica(db: Session, solicitud_id: int) -> dict:
    fila = fila_de(db, solicitud_id)
    if fila is None or fila.reintegro is None or fila.reintegro.aviso_en is None or fila.reintegro.deposito_en is not None:
        raise NoEncontrado("La solicitud no existe")
    return pieza(fila.reintegro, fila)
