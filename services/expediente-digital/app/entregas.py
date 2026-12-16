import re
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.actor import actor, exige
from app.db import sesion
from app.formalizacion import CARGA, CLASE_CONTRATO, _hectareas, fila_de, guardar_archivo, leer_pdf
from app.modelos import EntregaAviso, MovimientoPresupuesto, Solicitud
from app.nombres import uniformar_nombres
from app.solicitudes import es_navidad, marcar, serializar
from app.superficie import numero_superficie

router = APIRouter(prefix="/interno/v1", tags=["entregas"])


def acceso(quien: dict, puesto: str) -> None:
    exige(quien, {puesto})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


def _contrato_en_expediente(fila: Solicitud) -> bool:
    if fila.contrato is not None and fila.contrato.formalizado:
        return True
    if fila.estado not in {"resuelta", "formalizada"} or fila.resolucion is None or fila.resolucion.resultado != "aprobada":
        return False
    return any(documento.clase == CLASE_CONTRATO for documento in fila.documentos)


def corresponde(fila: Solicitud, quien: dict) -> bool:
    if not _contrato_en_expediente(fila):
        return False
    if quien["puesto"] == "fiduciaria":
        return fila.programa == "PSA"
    if quien["puesto"] == "administracion_finanzas":
        return fila.programa != "PSA" and not es_navidad(fila)
    return False


def _dinero(numero: Decimal) -> Decimal:
    return numero.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _dato(datos: dict, clave: str) -> Decimal:
    return numero_superficie(datos.get(clave)) or Decimal(0)


def _escalar(partes: list[tuple[Decimal, Decimal]], tope: Decimal | None) -> Decimal | None:
    suma = sum((hectareas for hectareas, _cuota in partes), Decimal(0))
    if suma <= 0:
        return None
    factor = tope / suma if tope is not None and tope < suma else Decimal(1)
    return _dinero(sum((hectareas * factor * cuota for hectareas, cuota in partes), Decimal(0)))


def _monto_reglas(fila: Solicitud) -> Decimal | None:
    hectareas = _hectareas(fila)
    datos = dict(fila.datos_tecnicos or {})
    if fila.programa == "CC":
        if hectareas is None:
            return None
        if hectareas < 1:
            return Decimal("0.00")
        return _dinero(min(hectareas, Decimal("200")) * Decimal("2000"))
    if fila.programa == "PSA":
        visita = dict((fila.informe_visita or {}).get("datos") or {})
        alta = numero_superficie(visita.get("cuenca_alta"))
        media = numero_superficie(visita.get("cuenca_media"))
        alta_domina = alta is not None and alta > 50
        media_domina = not alta_domina and media is not None and media > 50
        if hectareas is None or not (alta_domina or media_domina):
            return None
        if alta_domina:
            cuota = Decimal("3600") if fila.tiene_certificado else Decimal("3500")
            maximo = Decimal("450") if fila.tiene_certificado else Decimal("400")
        else:
            cuota = Decimal("1700") if fila.tiene_certificado else Decimal("1500")
            maximo = Decimal("300")
        return _dinero(min(hectareas, maximo) * cuota)
    if fila.programa == "RHF":
        partes = [
            (_dato(datos, "modalidad_uno"), Decimal("30000")),
            (_dato(datos, "modalidad_dos"), Decimal("14000")),
            (_dato(datos, "bosques_agua"), Decimal("3500")),
            (_dato(datos, "preservacion_2023") + _dato(datos, "preservacion_2024") + _dato(datos, "preservacion_2025"), Decimal("3000")),
        ]
        return _escalar([(hectareas, cuota) for hectareas, cuota in partes if hectareas > 0], hectareas)
    if fila.programa == "PS":
        comercial = sum((_dato(datos, clave) for clave in ("maderable", "navideno", "agave", "celulosico", "dendroenergeticos", "follaje", "biocombustible", "agroforestal", "otros")), Decimal(0))
        if comercial <= 0:
            comercial = _dato(datos, "comercial")
        partes = [
            (comercial, Decimal("10000")),
            (_dato(datos, "mantenimiento_2023") + _dato(datos, "mantenimiento_2024") + _dato(datos, "mantenimiento_2025"), Decimal("5000")),
        ]
        return _escalar([(hectareas, cuota) for hectareas, cuota in partes if hectareas > 0], hectareas)
    if fila.programa == "MFS":
        return _monto_mfs(datos, hectareas)
    return None


def _monto_mfs(datos: dict, hectareas: Decimal | None) -> Decimal | None:
    conceptos: list[Decimal] = []
    maderable = datos.get("etf_maderable") == "si"
    no_maderable = datos.get("etf_no_maderable") == "si" or datos.get("etf_pmf") == "si"
    if datos.get("etf_dtu") == "si":
        conceptos.append(Decimal("175000"))
    elif datos.get("etf_uma") == "si":
        conceptos.append(Decimal("30000"))
    elif datos.get("etf_informe") == "si" and not maderable and not no_maderable:
        conceptos.append(Decimal("30000"))
    elif maderable or no_maderable:
        if hectareas is None:
            return None
        if not maderable and no_maderable:
            conceptos.append(Decimal("25000"))
        elif hectareas > 250:
            conceptos.append(Decimal("175000") if no_maderable else Decimal("165000"))
        elif hectareas > 95:
            conceptos.append(Decimal("75000") if no_maderable else Decimal("65000"))
        elif hectareas > 7:
            conceptos.append(Decimal("30000"))
        else:
            return None
    if datos.get("fsc_grupal") == "si":
        conceptos.append(Decimal("600000"))
    if datos.get("fsc_cadena") == "si":
        conceptos.append(Decimal("140000"))
    if datos.get("fsc_mantenimiento_grupal") == "si":
        conceptos.append(Decimal("130000"))
    if datos.get("fsc_mantenimiento_cadena") == "si":
        conceptos.append(Decimal("95600"))
    if datos.get("fsc_ecosistemicos") == "si":
        conceptos.append(Decimal("20000"))
    if not conceptos:
        return None
    return _dinero(sum(conceptos, Decimal(0)))


def _marcas(db: Session) -> dict[str, dict]:
    marcas = {}
    for programa in ("CC", "PSA", "RHF", "PS", "MFS"):
        ultimo = db.scalar(select(MovimientoPresupuesto).where(
            MovimientoPresupuesto.programa == programa,
            MovimientoPresupuesto.tipo == "lista_publicada",
        ).order_by(MovimientoPresupuesto.id.desc()))
        marcas[programa] = dict(((ultimo.detalle or {}).get("solicitudes") or {}) if ultimo else {})
    return marcas


def _monto(fila: Solicitud, marcas: dict[str, dict]) -> Decimal | None:
    guardado = (marcas.get(fila.programa) or {}).get(str(fila.id))
    if guardado:
        return _dinero(Decimal(int(guardado)))
    return _monto_reglas(fila)


def _corte(fila: Solicitud) -> tuple[int | None, str]:
    if fila.programa == "CC":
        hectareas = _hectareas(fila)
        if hectareas is None:
            return None, "Falta la superficie asignada para separar el primer pago."
        if hectareas > 5:
            return 70, "La superficie asignada es mayor a 5 ha. El primer pago es del 70 % del monto de la lista y el resto queda después del cumplimiento."
        return 100, "La superficie asignada es de hasta 5 ha. El pago es del 100 % del monto de la lista."
    if fila.programa == "PSA":
        return 70, "El cheque nominativo es del 70 % del monto de la lista. El cobro tiene tres meses. No se pide CLABE."
    if fila.programa == "RHF":
        return 70, "La primera ministración es del 70 % del monto de la lista, por transferencia. El vale de planta se entrega aparte y no es dinero."
    if fila.programa == "PS":
        return 70, "La primera ministración es del 70 % del monto de la lista, por transferencia. El vale de planta se entrega aparte. El concepto III no tiene esta ministración."
    if fila.programa == "MFS":
        datos = dict(fila.datos_tecnicos or {})
        certificacion = any(datos.get(clave) == "si" for clave in ("fsc_grupal", "fsc_cadena", "fsc_mantenimiento_grupal", "fsc_mantenimiento_cadena", "fsc_ecosistemicos"))
        estudio = any(datos.get(clave) == "si" for clave in ("etf_maderable", "etf_no_maderable", "etf_pmf", "etf_dtu", "etf_uma", "etf_informe"))
        if certificacion and not estudio:
            return 50, "La primera ministración de la certificación es del 50 % del monto de la lista."
        if estudio and not certificacion:
            return 70, "La primera ministración de estudios técnicos es del 70 % del monto de la lista."
        return None, "La primera ministración es del 70 % en estudios técnicos y del 50 % en certificación."
    return None, ""


def _archivo_contrato(fila: Solicitud):
    adhesion = next((documento for documento in fila.documentos if documento.clase == CLASE_CONTRATO), None)
    if adhesion is not None:
        return adhesion
    if fila.contrato is None:
        return None
    return next((documento for documento in fila.documentos if documento.id == fila.contrato.documento_id), None)


def pago_de(fila: Solicitud, marcas: dict[str, dict]) -> dict:
    archivo = _archivo_contrato(fila)
    monto = _monto(fila, marcas)
    porcentaje, texto = _corte(fila)
    inicial = _dinero(monto * Decimal(porcentaje) / Decimal(100)) if monto is not None and porcentaje is not None else None
    return {
        "documento_id": archivo.id if archivo is not None else None,
        "nombre": archivo.nombre if archivo is not None else "",
        "titulo": (archivo.titulo if archivo is not None and archivo.titulo else "Contrato de adhesión"),
        "monto": f"{monto:.2f}" if monto is not None else None,
        "porcentaje": porcentaje,
        "monto_inicial": f"{inicial:.2f}" if inicial is not None else None,
        "texto": texto,
    }


def respuesta(fila: Solicitud, quien: dict, marcas: dict[str, dict]) -> dict:
    return {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante, "pago": pago_de(fila, marcas)}


def bandeja(puesto: str, db: Session, quien: dict) -> list[dict]:
    acceso(quien, puesto)
    filas = db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).all()
    marcas = _marcas(db)
    return [respuesta(fila, quien, marcas) for fila in filas if corresponde(fila, quien)]


def detalle(puesto: str, solicitud_id: int, db: Session, quien: dict) -> dict:
    acceso(quien, puesto)
    fila = fila_de(db, solicitud_id)
    if fila is None or not corresponde(fila, quien):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return respuesta(fila, quien, _marcas(db))


def registrar(puesto: str, solicitud_id: int, fecha_texto: str, tipo: str, monto: str, archivo: UploadFile | None, db: Session, quien: dict) -> dict:
    acceso(quien, puesto)
    try:
        dia = date.fromisoformat(fecha_texto)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail="La fecha de la entrega no es válida") from exc
    tipo_limpio = tipo.strip()
    monto_limpio = monto.strip().replace("$", "").replace(",", "").replace(" ", "")
    if not tipo_limpio or len(tipo_limpio) > 120:
        raise HTTPException(status_code=422, detail="Escribe el concepto")
    if not re.fullmatch(r"\d{1,12}(\.\d{1,2})?", monto_limpio):
        raise HTTPException(status_code=422, detail="El monto debe ser un número")
    cantidad = Decimal(monto_limpio)
    if cantidad <= 0:
        raise HTTPException(status_code=422, detail="El monto debe ser un número")
    monto_limpio = f"{cantidad:.2f}"
    pdf = leer_pdf(archivo)
    if pdf is None:
        raise HTTPException(status_code=422, detail="La evidencia debe ser un PDF válido")
    fila = db.scalar(select(Solicitud).options(*CARGA).where(Solicitud.id == solicitud_id).with_for_update())
    if fila is None or not corresponde(fila, quien):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    documento = guardar_archivo(solicitud_id, pdf[0], pdf[1], "comprobante_entrega", "Comprobante de entrega", quien["id"], db)
    db.add(EntregaAviso(solicitud_id=solicitud_id, fecha=dia, tipo=tipo_limpio, monto=monto_limpio, documento_id=documento.id, confirmada=False, usuario_id=quien["id"]))
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos", "entregas"])
    fila = fila_de(db, solicitud_id)
    uniformar_nombres(fila)
    cuerpo = respuesta(fila, quien, _marcas(db))
    db.commit()
    return cuerpo


@router.get("/finanzas/entregas")
def bandeja_finanzas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return bandeja("administracion_finanzas", db, quien)


@router.get("/finanzas/entregas/{solicitud_id}")
def detalle_finanzas(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return detalle("administracion_finanzas", solicitud_id, db, quien)


@router.post("/finanzas/entregas/{solicitud_id}", status_code=201)
def registrar_finanzas(solicitud_id: int, fecha: str = Form(...), tipo: str = Form(...), monto: str = Form(...),
                       archivo: UploadFile | None = File(None), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return registrar("administracion_finanzas", solicitud_id, fecha, tipo, monto, archivo, db, quien)


@router.get("/fiduciaria/entregas")
def bandeja_fiduciaria(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return bandeja("fiduciaria", db, quien)


@router.get("/fiduciaria/entregas/{solicitud_id}")
def detalle_fiduciaria(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return detalle("fiduciaria", solicitud_id, db, quien)


@router.post("/fiduciaria/entregas/{solicitud_id}", status_code=201)
def registrar_fiduciaria(solicitud_id: int, fecha: str = Form(...), tipo: str = Form(...), monto: str = Form(...),
                         archivo: UploadFile | None = File(None), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return registrar("fiduciaria", solicitud_id, fecha, tipo, monto, archivo, db, quien)


@router.post("/entregas/{entrega_id}/confirmar")
def confirmar(entrega_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"solicitante"})
    aviso = db.get(EntregaAviso, entrega_id)
    if aviso is None:
        raise HTTPException(status_code=404, detail="El aviso no existe")
    fila = fila_de(db, aviso.solicitud_id)
    if fila is None or fila.cuenta_id != quien["id"]:
        raise HTTPException(status_code=404, detail="El aviso no existe")
    if aviso.confirmada:
        raise HTTPException(status_code=409, detail="La recepción ya quedó confirmada")
    aviso.confirmada = True
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["entregas"])
    fila = fila_de(db, fila.id)
    cuerpo = serializar(fila, quien)
    db.commit()
    return cuerpo
