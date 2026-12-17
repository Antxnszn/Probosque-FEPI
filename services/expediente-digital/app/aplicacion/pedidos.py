"""Casos de uso de los pedidos de pago y sus avisos.

Coordinan la propuesta de ministración del servicio de Formalización, la
generación del oficio y la persistencia del pedido. No conocen FastAPI.
"""

import textwrap
from datetime import date, datetime, timezone
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.general.acceso import puede_pedido
from app.general.adhesion import documento, documento_contrato
from app.general.errores import Conflicto, DatoInvalido, NoEncontrado
from app.infraestructura.clientes.formalizacion import PlanPago, planes_de_pago
from app.infraestructura.documentos.acuse import PROGRAMAS, pdf_de_lineas, texto_fecha
from app.infraestructura.documentos.archivos import ArchivoSubido, leer_pdf
from app.infraestructura.modelos import EntregaAviso, PedidoPago, Solicitud
from app.infraestructura.persistencia.documentos import guardar_archivo
from app.infraestructura.persistencia.nombres import uniformar_nombres
from app.infraestructura.persistencia.presupuesto import marcas_publicadas
from app.infraestructura.persistencia.solicitudes import CARGA, fila_de, marcar
from app.programas.periodo import periodo_de, pide_clabe


def _pedido(fila: Solicitud, orden: int) -> PedidoPago | None:
    return next((pedido for pedido in fila.pedidos if pedido.orden == orden), None)


def _destino(fila: Solicitud) -> str:
    return "fiduciaria" if periodo_de(fila.programa).fiduciaria else "finanzas"


def _etiqueta(orden: int, porcentaje: int) -> str:
    cual = "Primera" if orden == 1 else "Segunda"
    return f"{cual}, {porcentaje} %"


def vista(fila: Solicitud, orden: int, plan: PlanPago) -> dict:
    pedido = _pedido(fila, orden)
    if pedido is not None:
        porcentaje, monto = pedido.porcentaje, Decimal(pedido.monto)
        estado, abre, motivo = pedido.estado, True, ""
    elif orden == 1:
        porcentaje, monto = plan.porcentaje, plan.inicial
        estado, abre, motivo = "sin_oficio", True, ""
    else:
        porcentaje, monto = 100 - plan.porcentaje, plan.segunda
        estado, abre, motivo = plan.estado_segunda, plan.estado_segunda == "sin_oficio", plan.motivo
    banco = fila.datos_bancarios or {}
    oficio = next((item for item in fila.documentos if pedido is not None and item.id == pedido.oficio_id), None)
    comprobante = next((item for item in fila.documentos if pedido is not None and item.id == pedido.comprobante_id), None)
    contrato = documento_contrato(fila)
    identificacion = documento(fila, "identificacion")
    dictamen = documento(fila, "dictamen_tecnico")
    return {
        "id": fila.id * 10 + orden,
        "solicitud_id": fila.id,
        "orden": orden,
        "folio": fila.folio or "",
        "nombre_solicitante": fila.nombre_solicitante,
        "nombre_predio": fila.nombre_predio or "",
        "programa": fila.programa,
        "delegacion": fila.delegacion,
        "etiqueta": _etiqueta(orden, porcentaje),
        "porcentaje": porcentaje,
        "monto": f"{monto:.2f}",
        "monto_lista": f"{plan.monto:.2f}",
        "medio": pedido.medio if pedido is not None else ("cheque" if periodo_de(fila.programa).fiduciaria else ""),
        "destino": _destino(fila),
        "pedido": estado,
        "puede_abrir": abre,
        "motivo": motivo,
        "texto": plan.texto,
        "pide_clabe": pide_clabe(fila),
        "banco": banco.get("banco", ""),
        "cuenta": banco.get("cuenta", ""),
        "clabe": banco.get("clabe", ""),
        "oficio_id": oficio.id if oficio is not None else None,
        "oficio_nombre": oficio.nombre if oficio is not None else "",
        "contrato_id": contrato.id if contrato is not None else None,
        "contrato_nombre": contrato.nombre if contrato is not None else "",
        "identificacion_id": identificacion.id if identificacion is not None else None,
        "identificacion_nombre": identificacion.nombre if identificacion is not None else "",
        "dictamen_id": dictamen.id if dictamen is not None else None,
        "dictamen_nombre": dictamen.nombre if dictamen is not None else "",
        "comprobante_id": comprobante.id if comprobante is not None else None,
        "comprobante_nombre": comprobante.nombre if comprobante is not None else "",
        "fecha_aviso": pedido.fecha_aviso.isoformat() if pedido is not None and pedido.fecha_aviso is not None else None,
    }


def _renglones(fila: Solicitud, plan: PlanPago) -> list[dict]:
    if plan.inicial is None:
        return []
    renglones = [vista(fila, 1, plan)]
    if plan.segunda is not None:
        renglones.append(vista(fila, 2, plan))
    return renglones


def _visible(puesto: str, renglon: dict) -> bool:
    if puesto == "delegacion":
        return True
    if puesto == "area_tecnica":
        return renglon["pedido"] in {"oficio", "turnado", "avisado"}
    return renglon["pedido"] in {"turnado", "avisado"}


def _plan(fila: Solicitud, orden: int, db: Session) -> PlanPago:
    plan = planes_de_pago([fila], marcas_publicadas(db))[fila.id]
    if plan.inicial is None or orden not in {1, 2}:
        raise NoEncontrado("La solicitud no existe")
    if orden == 2 and plan.segunda is None:
        raise NoEncontrado("Esta solicitud tiene un solo pago")
    return plan


def _orden(texto: str) -> int:
    if texto not in {"1", "2"}:
        raise DatoInvalido("La ministración no es válida")
    return int(texto)


def _pesos(monto: str) -> str:
    entero, decimales = f"{Decimal(monto):.2f}".split(".")
    grupos = []
    while entero:
        grupos.append(entero[-3:])
        entero = entero[:-3]
    return f"${','.join(reversed(grupos))}.{decimales}"


def _medio_texto(medio: str) -> str:
    if medio == "cheque_excepcional":
        return "Cheque excepcional"
    if medio == "cheque":
        return "Cheque nominativo"
    return "Transferencia electrónica"


def _lineas_oficio(fila: Solicitud, renglon: dict, medio: str, emisor: str) -> list[tuple[int, str]]:
    programa = PROGRAMAS.get(fila.programa, fila.programa)
    crudas: list[tuple[int, str]] = [
        (16, "PROBOSQUE"),
        (11, f"Delegación Regional Forestal de {fila.delegacion}"),
        (14, "Oficio de solicitud de pago"),
        (11, "La delegación solicita esta ministración. El monto y el medio quedan como los fija la regla del programa."),
        (11, ""),
        (12, "Solicitud"),
        (11, f"Folio: {fila.folio or 'Sin folio'}"),
        (11, f"Persona beneficiaria: {fila.nombre_solicitante or '-'}"),
        (11, f"Predio: {fila.nombre_predio or 'Sin predio'}"),
        (11, f"Municipio: {fila.municipio or '-'}"),
        (11, f"Programa: {programa}"),
        (11, f"Ministración: {renglon['etiqueta']}"),
        (11, f"Monto: {_pesos(renglon['monto'])}"),
        (11, f"Medio de entrega: {_medio_texto(medio)}"),
    ]
    if medio == "transferencia":
        crudas.extend(
            [
                (11, f"Banco: {renglon['banco'] or 'Sin banco'}"),
                (11, f"Número de cuenta: {renglon['cuenta'] or 'Sin cuenta'}"),
                (11, f"CLABE: {renglon['clabe'] or 'Sin CLABE'}"),
            ]
        )
    if medio == "cheque_excepcional":
        crudas.append((11, "El cheque excepcional requiere el visto bueno de la Dirección de Restauración y Fomento Forestal."))
    if medio == "cheque":
        crudas.append((11, "El cheque lo emite la fiduciaria. La delegación lo entrega. El cobro tiene tres meses."))
    crudas.extend(
        [
            (11, ""),
            (11, f"Emite: {emisor or 'Delegación ' + fila.delegacion}"),
            (11, f"Fecha: {texto_fecha(datetime.now(timezone.utc))} (Ciudad de México)"),
        ]
    )
    return [(tam, parte) for tam, texto in crudas for parte in (textwrap.wrap(texto, 90) or [""])]


def bandeja(puesto: str, db: Session, quien: dict) -> list[dict]:
    filas = db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).all()
    visibles = [fila for fila in filas if puede_pedido(fila, quien, puesto)]
    planes = planes_de_pago(visibles, marcas_publicadas(db))
    return [
        renglon
        for fila in visibles
        for renglon in _renglones(fila, planes[fila.id])
        if _visible(puesto, renglon)
    ]


def detalle(puesto: str, solicitud_id: int, orden: int, db: Session, quien: dict) -> dict:
    fila = fila_de(db, solicitud_id)
    if fila is None or not puede_pedido(fila, quien, puesto):
        raise NoEncontrado("La solicitud no existe")
    plan = _plan(fila, orden, db)
    renglon = vista(fila, orden, plan)
    if not _visible(puesto, renglon):
        raise NoEncontrado("La solicitud no existe")
    return renglon


def enviar_oficio(solicitud_id: int, orden_texto: str, medio: str, emisor: str, db: Session, quien: dict) -> dict:
    orden = _orden(orden_texto)
    fila = fila_de(db, solicitud_id, bloquear=True)
    if fila is None or not puede_pedido(fila, quien, "delegacion"):
        raise NoEncontrado("La solicitud no existe")
    if _pedido(fila, orden) is not None:
        raise Conflicto("El oficio ya está en el expediente")
    plan = _plan(fila, orden, db)
    renglon = vista(fila, orden, plan)
    if not renglon["puede_abrir"] or renglon["pedido"] != "sin_oficio":
        raise Conflicto(renglon["motivo"] or "El oficio todavía no se puede enviar")
    if periodo_de(fila.programa).fiduciaria:
        medio_limpio = "cheque"
    else:
        medio_limpio = medio.strip()
        if medio_limpio not in {"transferencia", "cheque_excepcional"}:
            raise DatoInvalido("Elige el medio de entrega")
    nombre = f"Oficio-{fila.folio or fila.id}-{orden}.pdf"
    documento = guardar_archivo(
        solicitud_id,
        pdf_de_lineas(_lineas_oficio(fila, renglon, medio_limpio, emisor.strip()[:200])),
        nombre,
        "oficio_pago",
        "Oficio de solicitud de pago",
        quien["id"],
        db,
    )
    db.add(
        PedidoPago(
            solicitud_id=solicitud_id,
            orden=orden,
            porcentaje=renglon["porcentaje"],
            monto=renglon["monto"],
            medio=medio_limpio,
            estado="oficio",
            oficio_id=documento.id,
            usuario_id=quien["id"],
        )
    )
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos", "pedidos"])
    fila = fila_de(db, solicitud_id)
    uniformar_nombres(fila)
    cuerpo = vista(fila, orden, plan)
    db.commit()
    return cuerpo


def turnar(solicitud_id: int, orden_texto: str, db: Session, quien: dict) -> dict:
    orden = _orden(orden_texto)
    fila = fila_de(db, solicitud_id, bloquear=True)
    if fila is None or not puede_pedido(fila, quien, "area_tecnica"):
        raise NoEncontrado("La solicitud no existe")
    pedido = _pedido(fila, orden)
    if pedido is None:
        raise NoEncontrado("La solicitud no existe")
    if pedido.estado != "oficio":
        raise Conflicto("El oficio ya se turnó")
    plan = _plan(fila, orden, db)
    pedido.estado = "turnado"
    pedido.turno_usuario_id = quien["id"]
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["pedidos"])
    fila = fila_de(db, solicitud_id)
    uniformar_nombres(fila)
    cuerpo = vista(fila, orden, plan)
    db.commit()
    return cuerpo


def _tipo_aviso(pedido: PedidoPago) -> str:
    cual = "Primera" if pedido.orden == 1 else "Segunda"
    base = f"{cual} ministración, {pedido.porcentaje} %"
    if pedido.medio in {"cheque", "cheque_excepcional"}:
        return f"{base}, cheque"
    return base


def avisar(
    puesto: str,
    solicitud_id: int,
    orden_texto: str,
    fecha_texto: str,
    archivo: ArchivoSubido | None,
    db: Session,
    quien: dict,
) -> dict:
    orden = _orden(orden_texto)
    try:
        dia = date.fromisoformat(fecha_texto)
    except ValueError as exc:
        raise DatoInvalido("La fecha del aviso no es válida") from exc
    pdf = leer_pdf(archivo)
    if pdf is None:
        raise DatoInvalido("El comprobante debe ser un PDF válido")
    fila = fila_de(db, solicitud_id, bloquear=True)
    if fila is None or not puede_pedido(fila, quien, puesto):
        raise NoEncontrado("La solicitud no existe")
    pedido = _pedido(fila, orden)
    if pedido is None or pedido.estado == "oficio":
        raise NoEncontrado("La solicitud no existe")
    if pedido.estado == "avisado":
        raise Conflicto("El aviso ya está en el expediente")
    if _destino(fila) != ("fiduciaria" if puesto == "fiduciaria" else "finanzas"):
        raise NoEncontrado("La solicitud no existe")
    plan = _plan(fila, orden, db)
    titulo = "Póliza del cheque" if pedido.medio in {"cheque", "cheque_excepcional"} else "Comprobante de la transferencia"
    documento = guardar_archivo(solicitud_id, pdf[0], pdf[1], "comprobante_entrega", titulo, quien["id"], db)
    pedido.estado = "avisado"
    pedido.comprobante_id = documento.id
    pedido.fecha_aviso = dia
    pedido.aviso_usuario_id = quien["id"]
    db.add(
        EntregaAviso(
            solicitud_id=solicitud_id,
            fecha=dia,
            tipo=_tipo_aviso(pedido),
            monto=pedido.monto,
            documento_id=documento.id,
            confirmada=False,
            usuario_id=quien["id"],
        )
    )
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos", "pedidos", "entregas"])
    fila = fila_de(db, solicitud_id)
    uniformar_nombres(fila)
    cuerpo = vista(fila, orden, plan)
    db.commit()
    return cuerpo
