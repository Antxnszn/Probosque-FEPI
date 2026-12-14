"""Cierre del apoyo, los tres expedientes, la queja y los conteos de UIPPE."""

from datetime import datetime

from fastapi import APIRouter, Depends, Form, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.acuse import PROGRAMAS, _pdf
from app.actor import actor, exige
from app.db import sesion
from app.formalizacion import acceso_seguimiento, fila_de, guardar_archivo
from app.modelos import Queja, Solicitud
from app.nombres import uniformar_nombres
from app.solicitudes import CIERRE_ARCHIVOS, _cierre, marcar, serializar

router = APIRouter(prefix="/interno/v1", tags=["cierre"])
TIPOS = {"cierre", "terminacion", "reintegro"}
PROGRAMAS_ORDEN = ("CC", "PSA", "RHF", "PS", "MFS")


def _acceso_archivo(quien: dict) -> None:
    exige(quien, {"gestion_documental", "uippe"})


def _linea(tamano: int, texto: str) -> tuple[int, str]:
    return tamano, " ".join(texto.split())[:110]


def _pagos(fila: Solicitud) -> list[tuple[int, str]]:
    lineas = [
        _linea(16, "Expediente de pagos"),
        _linea(11, ""),
        _linea(11, f"{PROGRAMAS.get(fila.programa, fila.programa)}. Folio {fila.folio or 'sin folio'}."),
        _linea(11, f"Persona: {fila.nombre_solicitante}. Predio: {fila.nombre_predio or 'sin predio'}."),
        _linea(11, "Contrato formalizado." if fila.contrato is not None and fila.contrato.formalizado else "Sin contrato formalizado."),
        _linea(11, ""),
    ]
    if not fila.entregas:
        lineas.append(_linea(11, "Sin aviso de entrega."))
        return lineas
    for entrega in fila.entregas:
        lineas.append(_linea(11, f"{entrega.fecha.isoformat()}. {entrega.tipo}. Monto {entrega.monto}."))
    return lineas


def _predio(fila: Solicitud) -> list[tuple[int, str]]:
    return [
        _linea(16, "Expediente del predio"),
        _linea(11, ""),
        _linea(11, f"Predio: {fila.nombre_predio or 'sin predio'}. Municipio: {fila.municipio or 'sin municipio'}."),
        _linea(11, f"Delegación: {fila.delegacion}. Localidad: {fila.localidad or 'sin localidad'}."),
        _linea(11, f"Superficie registrada: {fila.superficie_ha} ha. Tipo: {fila.tipo}."),
        _linea(11, "El predio tiene polígono." if fila.wkt else "El predio no tiene polígono."),
    ]


def _administrativo(fila: Solicitud) -> list[tuple[int, str]]:
    resolucion = fila.resolucion.resultado if fila.resolucion is not None else "sin resolución"
    return [
        _linea(16, "Expediente administrativo"),
        _linea(11, ""),
        _linea(11, f"{fila.nombre_solicitante}. {PROGRAMAS.get(fila.programa, fila.programa)}. Folio {fila.folio or 'sin folio'}."),
        _linea(11, f"Recepción: {fila.quien_recibio or 'sin registro'}. {fila.fecha_recepcion.isoformat() if fila.fecha_recepcion else 'sin fecha'}."),
        _linea(11, f"Dictamen jurídico: {fila.dictamen_juridico or 'sin dictamen'}. Dictamen técnico: {fila.dictamen_tecnico or 'sin dictamen'}."),
        _linea(11, f"Resolución: {resolucion}. Informe: {fila.informe_marca or 'sin marca'}."),
        _linea(11, f"Resultado del apoyo: {fila.cierre_tipo}."),
    ]


def _generar(fila: Solicitud, quien_id: int, db: Session) -> None:
    piezas = {"pagos": _pagos(fila), "predio": _predio(fila), "administrativo": _administrativo(fila)}
    for clave, clase, titulo in CIERRE_ARCHIVOS:
        guardar_archivo(fila.id, _pdf(piezas[clave]), f"{clave}.pdf", clase, titulo, quien_id, db)


def _pieza(fila: Queja) -> dict:
    solicitud = fila.solicitud
    return {
        "id": fila.id,
        "solicitud_id": fila.solicitud_id,
        "nombre": solicitud.nombre_solicitante,
        "programa": solicitud.programa,
        "nombre_predio": solicitud.nombre_predio,
        "texto": fila.texto,
        "respuesta": fila.respuesta or "",
    }


@router.post("/seguimiento/solicitudes/{solicitud_id}/cierre")
def registrar_cierre(solicitud_id: int, tipo: str = Form(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    if tipo not in TIPOS:
        raise HTTPException(status_code=422, detail="El resultado es cierre, terminación o reintegro")
    fila = fila_de(db, solicitud_id)
    if fila is None:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if fila.cierre_tipo:
        raise HTTPException(status_code=409, detail="El apoyo ya tiene cierre")
    if fila.estado != "formalizada":
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if fila.informe_marca != "completo":
        raise HTTPException(status_code=422, detail="Si el paquete de seguimiento no está completo, no se cierra el apoyo")
    fila.cierre_tipo = tipo
    fila.estado = "cerrada"
    _generar(fila, quien["id"], db)
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    fila = fila_de(db, fila.id)
    uniformar_nombres(fila)
    respuesta = {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}
    db.commit()
    return respuesta


@router.get("/archivo/solicitudes")
def bandeja_archivo(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    _acceso_archivo(quien)
    filas = db.scalars(
        select(Solicitud).options(selectinload(Solicitud.documentos)).where(Solicitud.cierre_tipo != "").order_by(Solicitud.id.desc())
    ).all()
    return [
        {
            "id": fila.id,
            "nombre_solicitante": fila.nombre_solicitante,
            "programa": fila.programa,
            "nombre_predio": fila.nombre_predio,
            "folio": fila.folio,
            "cierre": _cierre(fila),
        }
        for fila in filas
    ]


@router.get("/indicadores")
def indicadores(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"uippe"})
    conteos = {programa: {"beneficiario": 0, "lista_espera": 0, "fuera": 0} for programa in PROGRAMAS_ORDEN}
    filas = db.scalars(select(Solicitud).options(selectinload(Solicitud.resolucion))).all()
    for fila in filas:
        if fila.programa not in conteos or fila.resolucion is None:
            continue
        if fila.resolucion.resultado == "aprobada":
            conteos[fila.programa]["beneficiario"] += 1
        elif fila.resolucion.resultado == "lista_espera":
            conteos[fila.programa]["lista_espera"] += 1
        elif fila.resolucion.resultado == "no_aprobada":
            conteos[fila.programa]["fuera"] += 1
    return [{"programa": programa, **conteos[programa]} for programa in PROGRAMAS_ORDEN]


@router.post("/quejas")
def presentar_queja(solicitud_id: int = Form(...), texto: str = Form(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"solicitante"})
    fila = fila_de(db, solicitud_id)
    if fila is None or fila.cuenta_id != quien["id"]:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if fila.resolucion is None or fila.resolucion.resultado != "aprobada":
        raise HTTPException(status_code=422, detail="Si quien solicita no es beneficiario, la queja no se guarda")
    limpio = " ".join(texto.split())
    if not limpio:
        raise HTTPException(status_code=422, detail="La queja necesita un texto")
    if len(limpio) > 1000:
        raise HTTPException(status_code=422, detail="La queja admite 1000 caracteres")
    queja = Queja(solicitud_id=fila.id, cuenta_id=quien["id"], texto=limpio)
    db.add(queja)
    db.flush()
    db.refresh(queja)
    respuesta = _pieza(queja)
    db.commit()
    return respuesta


@router.get("/quejas")
def listar_quejas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    if quien["clase"] == "solicitante":
        consulta = select(Queja).options(selectinload(Queja.solicitud)).where(Queja.cuenta_id == quien["id"])
    elif quien["clase"] == "personal" and quien["puesto"] == "organo_control":
        consulta = select(Queja).options(selectinload(Queja.solicitud))
    else:
        raise HTTPException(status_code=403, detail="Este puesto no puede hacer esa operación")
    return [_pieza(fila) for fila in db.scalars(consulta.order_by(Queja.id.desc())).all()]


@router.post("/quejas/{queja_id}/respuesta")
def responder_queja(queja_id: int, respuesta: str = Form(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"organo_control"})
    fila = db.scalar(select(Queja).options(selectinload(Queja.solicitud)).where(Queja.id == queja_id))
    if fila is None:
        raise HTTPException(status_code=404, detail="La queja no existe")
    if fila.respuesta:
        raise HTTPException(status_code=409, detail="La queja ya tiene respuesta")
    limpio = " ".join(respuesta.split())
    if not limpio:
        raise HTTPException(status_code=422, detail="La respuesta necesita un texto")
    if len(limpio) > 1000:
        raise HTTPException(status_code=422, detail="La respuesta admite 1000 caracteres")
    fila.respuesta = limpio
    fila.usuario_id = quien["id"]
    fila.respondido_en = datetime.utcnow()
    db.flush()
    cuerpo = _pieza(fila)
    db.commit()
    return cuerpo
