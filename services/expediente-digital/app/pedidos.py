import textwrap
from datetime import date, datetime, timezone
from decimal import Decimal

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.acuse import PROGRAMAS, pdf_de_lineas, texto_fecha
from app.actor import actor, exige
from app.db import sesion
from app.entregas import _corte, _dinero, _marcas, _monto, _archivo_contrato, _contrato_en_expediente
from app.formalizacion import CARGA, guardar_archivo, leer_pdf
from app.modelos import DocumentoSolicitud, EntregaAviso, PedidoPago, Solicitud
from app.nombres import uniformar_nombres
from app.solicitudes import es_navidad, marcar, paquete_listo, pide_clabe

router = APIRouter(prefix="/interno/v1", tags=["pedidos"])
CARGA_PEDIDO = (*CARGA, selectinload(Solicitud.pedidos))


def _acceso(quien: dict, puesto: str) -> None:
    exige(quien, {puesto})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")
    if puesto == "delegacion" and not quien.get("delegacion"):
        raise HTTPException(status_code=403, detail="Falta la delegación")


def _cargar(db: Session, solicitud_id: int, bloquear: bool = False) -> Solicitud | None:
    consulta = select(Solicitud).options(*CARGA_PEDIDO).where(Solicitud.id == solicitud_id)
    if bloquear:
        consulta = consulta.with_for_update()
    return db.scalar(consulta)


def _documento(fila: Solicitud, clase: str) -> DocumentoSolicitud | None:
    return next((documento for documento in fila.documentos if documento.clase == clase), None)


def _pedido(fila: Solicitud, orden: int) -> PedidoPago | None:
    return next((pedido for pedido in fila.pedidos if pedido.orden == orden), None)


def informe_listo(fila: Solicitud) -> bool:
    return paquete_listo(fila) and fila.informe_marca == "completo"


def texto_informe(fila: Solicitud) -> str:
    if fila.programa == "CC":
        return "La segunda ministración espera el FO-PB-509-A o una minuta de verificación, y la marca de seguimiento."
    if fila.programa == "PSA":
        return "La segunda ministración espera el informe con la comprobación de gastos, una minuta de verificación y la marca de seguimiento."
    if fila.programa == "MFS":
        return "La segunda ministración espera la bitácora o la solicitud de auditoría, y la marca de seguimiento."
    if fila.programa == "RHF":
        return "La segunda ministración espera el formato de verificación de conclusión y la marca de seguimiento."
    if fila.programa == "PS":
        return "La segunda ministración espera el documento de verificación en campo y la marca de seguimiento."
    return "La segunda ministración espera el cierre del seguimiento."


def _candidata(fila: Solicitud) -> bool:
    return _contrato_en_expediente(fila) and not es_navidad(fila)


def _destino(fila: Solicitud) -> str:
    return "fiduciaria" if fila.programa == "PSA" else "finanzas"


def _etiqueta(orden: int, porcentaje: int) -> str:
    cual = "Primera" if orden == 1 else "Segunda"
    return f"{cual}, {porcentaje} %"


def _paso(fila: Solicitud, orden: int, pedido: PedidoPago | None, resto: Decimal | None = None) -> tuple[str, bool, str]:
    if pedido is not None:
        return pedido.estado, True, ""
    if orden == 1:
        return "sin_oficio", True, ""
    if any(visita.resultado == "incumplimiento" for visita in fila.visitas):
        return "reintegro", False, "La segunda ministración no se pide. El caso está en reintegro."
    primero = _pedido(fila, 1)
    if primero is None or primero.estado != "avisado":
        return "espera_primero", False, "La segunda ministración espera el aviso del primer pago."
    if not informe_listo(fila):
        return "espera_informe", False, texto_informe(fila)
    if orden == 2 and any(visita.resultado == "proporcional" for visita in fila.visitas) and (resto is not None and resto <= 0):
        return "cubierta", False, "La parte proporcional ya quedó cubierta con la primera ministración."
    return "sin_oficio", True, ""


def vista(fila: Solicitud, orden: int, porcentaje: int, monto: Decimal, texto: str, pedido: PedidoPago | None, monto_lista: Decimal) -> dict:
    if pedido is not None:
        porcentaje = pedido.porcentaje
        monto = Decimal(pedido.monto)
    estado, abre, motivo = _paso(fila, orden, pedido, monto if orden == 2 and pedido is None else None)
    banco = fila.datos_bancarios or {}
    oficio = next((documento for documento in fila.documentos if pedido is not None and documento.id == pedido.oficio_id), None)
    comprobante = next((documento for documento in fila.documentos if pedido is not None and documento.id == pedido.comprobante_id), None)
    contrato = _archivo_contrato(fila)
    identificacion = _documento(fila, "identificacion")
    dictamen = _documento(fila, "dictamen_tecnico")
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
        "monto_lista": f"{monto_lista:.2f}",
        "medio": pedido.medio if pedido is not None else ("cheque" if fila.programa == "PSA" else ""),
        "destino": _destino(fila),
        "pedido": estado,
        "puede_abrir": abre,
        "motivo": motivo,
        "texto": texto,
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


def _montos(fila: Solicitud, marcas: dict[str, dict]) -> tuple[Decimal, int, str, Decimal] | None:
    monto = _monto(fila, marcas)
    porcentaje, texto = _corte(fila)
    if monto is None or porcentaje is None:
        return None
    inicial = _dinero(monto * Decimal(porcentaje) / Decimal(100))
    return monto, porcentaje, texto, inicial


def _renglones(fila: Solicitud, marcas: dict[str, dict]) -> list[dict]:
    cifras = _montos(fila, marcas)
    if cifras is None:
        return []
    monto, porcentaje, texto, inicial = cifras
    primero = vista(fila, 1, porcentaje, inicial, texto, _pedido(fila, 1), monto)
    if porcentaje >= 100:
        return [primero]
    from app.reintegro import monto_segunda
    resto = monto_segunda(fila, monto, inicial)
    return [primero, vista(fila, 2, 100 - porcentaje, resto, texto, _pedido(fila, 2), monto)]


def _de_esta(fila: Solicitud, quien: dict, puesto: str) -> bool:
    if not _candidata(fila):
        return False
    if puesto == "delegacion":
        return fila.delegacion == quien.get("delegacion")
    if puesto == "area_tecnica":
        return True
    if puesto == "administracion_finanzas":
        return fila.programa != "PSA"
    if puesto == "fiduciaria":
        return fila.programa == "PSA"
    return False


def _visible(puesto: str, renglon: dict) -> bool:
    if puesto == "delegacion":
        return True
    if puesto == "area_tecnica":
        return renglon["pedido"] in {"oficio", "turnado", "avisado"}
    return renglon["pedido"] in {"turnado", "avisado"}


def bandeja(puesto: str, db: Session, quien: dict) -> list[dict]:
    _acceso(quien, puesto)
    filas = db.scalars(select(Solicitud).options(*CARGA_PEDIDO).order_by(Solicitud.id.desc())).all()
    marcas = _marcas(db)
    renglones = []
    for fila in filas:
        if not _de_esta(fila, quien, puesto):
            continue
        renglones.extend(renglon for renglon in _renglones(fila, marcas) if _visible(puesto, renglon))
    return renglones


def _renglon(fila: Solicitud, orden: int, marcas: dict[str, dict]) -> dict:
    cifras = _montos(fila, marcas)
    if cifras is None or orden not in {1, 2}:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    monto, porcentaje, texto, inicial = cifras
    if orden == 2 and porcentaje >= 100:
        raise HTTPException(status_code=404, detail="Esta solicitud tiene un solo pago")
    if orden == 1:
        return vista(fila, 1, porcentaje, inicial, texto, _pedido(fila, 1), monto)
    from app.reintegro import monto_segunda
    return vista(fila, 2, 100 - porcentaje, monto_segunda(fila, monto, inicial), texto, _pedido(fila, 2), monto)


def detalle(puesto: str, solicitud_id: int, orden: int, db: Session, quien: dict) -> dict:
    _acceso(quien, puesto)
    fila = _cargar(db, solicitud_id)
    if fila is None or not _de_esta(fila, quien, puesto):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    renglon = _renglon(fila, orden, _marcas(db))
    if not _visible(puesto, renglon):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return renglon


def _orden(texto: str) -> int:
    if texto not in {"1", "2"}:
        raise HTTPException(status_code=422, detail="La ministración no es válida")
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
        crudas.extend([
            (11, f"Banco: {renglon['banco'] or 'Sin banco'}"),
            (11, f"Número de cuenta: {renglon['cuenta'] or 'Sin cuenta'}"),
            (11, f"CLABE: {renglon['clabe'] or 'Sin CLABE'}"),
        ])
    if medio == "cheque_excepcional":
        crudas.append((11, "El cheque excepcional requiere el visto bueno de la Dirección de Restauración y Fomento Forestal."))
    if medio == "cheque":
        crudas.append((11, "El cheque lo emite la fiduciaria. La delegación lo entrega. El cobro tiene tres meses."))
    crudas.extend([
        (11, ""),
        (11, f"Emite: {emisor or 'Delegación ' + fila.delegacion}"),
        (11, f"Fecha: {texto_fecha(datetime.now(timezone.utc))} (Ciudad de México)"),
    ])
    return [(tam, parte) for tam, texto in crudas for parte in (textwrap.wrap(texto, 90) or [""])]


def enviar_oficio(solicitud_id: int, orden_texto: str, medio: str, emisor: str, db: Session, quien: dict) -> dict:
    _acceso(quien, "delegacion")
    orden = _orden(orden_texto)
    fila = _cargar(db, solicitud_id, bloquear=True)
    if fila is None or not _de_esta(fila, quien, "delegacion"):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if _pedido(fila, orden) is not None:
        raise HTTPException(status_code=409, detail="El oficio ya está en el expediente")
    renglon = _renglon(fila, orden, _marcas(db))
    if not renglon["puede_abrir"] or renglon["pedido"] != "sin_oficio":
        raise HTTPException(status_code=409, detail=renglon["motivo"] or "El oficio todavía no se puede enviar")
    if fila.programa == "PSA":
        medio_limpio = "cheque"
    else:
        medio_limpio = medio.strip()
        if medio_limpio not in {"transferencia", "cheque_excepcional"}:
            raise HTTPException(status_code=422, detail="Elige el medio de entrega")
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
    db.add(PedidoPago(
        solicitud_id=solicitud_id,
        orden=orden,
        porcentaje=renglon["porcentaje"],
        monto=renglon["monto"],
        medio=medio_limpio,
        estado="oficio",
        oficio_id=documento.id,
        usuario_id=quien["id"],
    ))
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos", "pedidos"])
    fila = _cargar(db, solicitud_id)
    uniformar_nombres(fila)
    cuerpo = _renglon(fila, orden, _marcas(db))
    db.commit()
    return cuerpo


def turnar(solicitud_id: int, orden_texto: str, db: Session, quien: dict) -> dict:
    _acceso(quien, "area_tecnica")
    orden = _orden(orden_texto)
    fila = _cargar(db, solicitud_id, bloquear=True)
    if fila is None or not _de_esta(fila, quien, "area_tecnica"):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    pedido = _pedido(fila, orden)
    if pedido is None:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if pedido.estado != "oficio":
        raise HTTPException(status_code=409, detail="El oficio ya se turnó")
    pedido.estado = "turnado"
    pedido.turno_usuario_id = quien["id"]
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["pedidos"])
    fila = _cargar(db, solicitud_id)
    uniformar_nombres(fila)
    cuerpo = _renglon(fila, orden, _marcas(db))
    db.commit()
    return cuerpo


def _tipo_aviso(pedido: PedidoPago) -> str:
    cual = "Primera" if pedido.orden == 1 else "Segunda"
    base = f"{cual} ministración, {pedido.porcentaje} %"
    if pedido.medio in {"cheque", "cheque_excepcional"}:
        return f"{base}, cheque"
    return base


def avisar(puesto: str, solicitud_id: int, orden_texto: str, fecha_texto: str, archivo: UploadFile | None, db: Session, quien: dict) -> dict:
    _acceso(quien, puesto)
    orden = _orden(orden_texto)
    try:
        dia = date.fromisoformat(fecha_texto)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="La fecha del aviso no es válida") from exc
    pdf = leer_pdf(archivo)
    if pdf is None:
        raise HTTPException(status_code=422, detail="El comprobante debe ser un PDF válido")
    fila = _cargar(db, solicitud_id, bloquear=True)
    if fila is None or not _de_esta(fila, quien, puesto):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    pedido = _pedido(fila, orden)
    if pedido is None or pedido.estado == "oficio":
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if pedido.estado == "avisado":
        raise HTTPException(status_code=409, detail="El aviso ya está en el expediente")
    if _destino(fila) != ("fiduciaria" if puesto == "fiduciaria" else "finanzas"):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    titulo = "Póliza del cheque" if pedido.medio in {"cheque", "cheque_excepcional"} else "Comprobante de la transferencia"
    documento = guardar_archivo(solicitud_id, pdf[0], pdf[1], "comprobante_entrega", titulo, quien["id"], db)
    pedido.estado = "avisado"
    pedido.comprobante_id = documento.id
    pedido.fecha_aviso = dia
    pedido.aviso_usuario_id = quien["id"]
    db.add(EntregaAviso(
        solicitud_id=solicitud_id,
        fecha=dia,
        tipo=_tipo_aviso(pedido),
        monto=pedido.monto,
        documento_id=documento.id,
        confirmada=False,
        usuario_id=quien["id"],
    ))
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos", "pedidos", "entregas"])
    fila = _cargar(db, solicitud_id)
    uniformar_nombres(fila)
    cuerpo = _renglon(fila, orden, _marcas(db))
    db.commit()
    return cuerpo


@router.get("/delegacion/pedidos")
def bandeja_delegacion(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return bandeja("delegacion", db, quien)


@router.get("/delegacion/pedidos/{solicitud_id}")
def detalle_delegacion(solicitud_id: int, orden: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return detalle("delegacion", solicitud_id, orden, db, quien)


@router.post("/delegacion/pedidos/{solicitud_id}", status_code=201)
def oficio_delegacion(solicitud_id: int, orden: str = Form(...), medio: str = Form(""), emisor: str = Form(""),
                      db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return enviar_oficio(solicitud_id, orden, medio, emisor, db, quien)


@router.get("/tecnica/pedidos")
def bandeja_tecnica(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return bandeja("area_tecnica", db, quien)


@router.get("/tecnica/pedidos/{solicitud_id}")
def detalle_tecnica(solicitud_id: int, orden: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return detalle("area_tecnica", solicitud_id, orden, db, quien)


@router.post("/tecnica/pedidos/{solicitud_id}/turnar")
def turnar_tecnica(solicitud_id: int, orden: str = Form(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return turnar(solicitud_id, orden, db, quien)


@router.get("/finanzas/pedidos")
def bandeja_finanzas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return bandeja("administracion_finanzas", db, quien)


@router.get("/finanzas/pedidos/{solicitud_id}")
def detalle_finanzas(solicitud_id: int, orden: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return detalle("administracion_finanzas", solicitud_id, orden, db, quien)


@router.post("/finanzas/pedidos/{solicitud_id}")
def aviso_finanzas(solicitud_id: int, orden: str = Form(...), fecha: str = Form(...), archivo: UploadFile | None = File(None),
                   db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return avisar("administracion_finanzas", solicitud_id, orden, fecha, archivo, db, quien)


@router.get("/fiduciaria/pedidos")
def bandeja_fiduciaria(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return bandeja("fiduciaria", db, quien)


@router.get("/fiduciaria/pedidos/{solicitud_id}")
def detalle_fiduciaria(solicitud_id: int, orden: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return detalle("fiduciaria", solicitud_id, orden, db, quien)


@router.post("/fiduciaria/pedidos/{solicitud_id}")
def aviso_fiduciaria(solicitud_id: int, orden: str = Form(...), fecha: str = Form(...), archivo: UploadFile | None = File(None),
                     db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return avisar("fiduciaria", solicitud_id, orden, fecha, archivo, db, quien)
