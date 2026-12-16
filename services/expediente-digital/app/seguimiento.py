from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.actor import actor, exige
from app.db import sesion
from app.persistencia.solicitudes import CARGA, fila_de
from app.formalizacion import guardar_archivo, leer_pdf, resumen_periodo
from app.geometria import carpeta_solicitud
from app.informe_visita import medicion_visita
from app.modelos import Solicitud, VisitaSeguimiento
from app.nombres import uniformar_nombres
from app.general.periodo import CLASE_MINUTA, en_periodo
from app.programas.periodo import paquete_listo, periodo_de
from app.solicitudes import marcar, serializar

router = APIRouter(prefix="/interno/v1", tags=["seguimiento"])


def _delegacion(quien: dict) -> None:
    exige(quien, {"delegacion"})
    if not quien["id"] or not quien.get("delegacion"):
        raise HTTPException(status_code=403, detail="Falta la delegación")


def _abierta(fila: Solicitud, quien: dict) -> Solicitud:
    if fila is None or not en_periodo(fila) or fila.delegacion != quien.get("delegacion"):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if fila.estado in {"cerrada", "archivada"}:
        raise HTTPException(status_code=409, detail="El apoyo ya está cerrado")
    return fila


def _fecha(texto: str) -> date:
    try:
        valor = date.fromisoformat(texto)
    except ValueError:
        raise HTTPException(status_code=422, detail="La fecha no es válida") from None
    if valor > date.today():
        raise HTTPException(status_code=422, detail="La fecha no puede ser posterior a hoy")
    return valor


def _soltar(fila: Solicitud) -> None:
    if fila.informe_marca == "completo" and not paquete_listo(fila):
        fila.informe_marca = ""
        fila.informe_correccion = ""


def _respuesta(fila: Solicitud, quien: dict, db: Session) -> dict:
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos", "visitas"])
    fila = fila_de(db, fila.id)
    uniformar_nombres(fila)
    return {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}


@router.get("/delegacion/seguimiento")
def bandeja(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    _delegacion(quien)
    filas = db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).all()
    return [resumen_periodo(fila) for fila in filas if en_periodo(fila) and fila.delegacion == quien["delegacion"]]


@router.get("/delegacion/seguimiento/{solicitud_id}")
def detalle(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    _delegacion(quien)
    fila = fila_de(db, solicitud_id)
    if fila is None or not en_periodo(fila) or fila.delegacion != quien["delegacion"]:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}


@router.post("/delegacion/seguimiento/{solicitud_id}/visitas", status_code=201)
def guardar_visita(solicitud_id: int, fecha: str = Form(...), archivo: UploadFile | None = File(None),
                   medicion: str = Form(""), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    _delegacion(quien)
    fila = _abierta(fila_de(db, solicitud_id), quien)
    dia = _fecha(fecha)
    pdf = leer_pdf(archivo)
    if pdf is None:
        raise HTTPException(status_code=422, detail="La minuta debe ser un PDF válido")
    datos = medicion_visita(fila, medicion)
    documento = guardar_archivo(fila.id, pdf[0], pdf[1], CLASE_MINUTA, "Minuta de visita", quien["id"], db)
    db.add(VisitaSeguimiento(solicitud_id=fila.id, fecha=dia, documento_id=documento.id, cierre=False, usuario_id=quien["id"], medicion=datos))
    respuesta = _respuesta(fila, quien, db)
    db.commit()
    return respuesta


@router.post("/delegacion/seguimiento/{solicitud_id}/visitas/{visita_id}")
def marcar_visita(solicitud_id: int, visita_id: int, cierre: str = Form(""), resultado: str = Form(""),
                  causa: str = Form(""), superficie: str = Form(""),
                  db: Session = Depends(sesion), quien: dict = Depends(actor)):
    _delegacion(quien)
    fila = _abierta(fila_de(db, solicitud_id, bloquear=True), quien)
    if not periodo_de(fila.programa).marca_visita:
        raise HTTPException(status_code=422, detail="En este programa la minuta no cierra el pago")
    visita = next((item for item in fila.visitas if item.id == visita_id), None)
    if visita is None:
        raise HTTPException(status_code=404, detail="La visita no existe")
    if resultado:
        from app.reintegro import aplicar_resultado
        aplicar_resultado(fila, visita, resultado, causa, superficie, db, quien)
    else:
        if cierre not in {"si", "no"}:
            raise HTTPException(status_code=422, detail="La marca de la minuta es si o no")
        if cierre == "si":
            for otra in fila.visitas:
                otra.cierre = otra.id == visita.id
        else:
            visita.cierre = False
    _soltar(fila)
    respuesta = _respuesta(fila, quien, db)
    db.commit()
    return respuesta


@router.post("/delegacion/seguimiento/{solicitud_id}/archivo")
def guardar_formato(solicitud_id: int, clave: str = Form(...), archivo: UploadFile | None = File(None),
                    db: Session = Depends(sesion), quien: dict = Depends(actor)):
    _delegacion(quien)
    fila = _abierta(fila_de(db, solicitud_id), quien)
    pieza = next((item for item in periodo_de(fila.programa).delegacion if item[0] == clave), None)
    if pieza is None:
        raise HTTPException(status_code=422, detail="Ese archivo no corresponde a este programa")
    pdf = leer_pdf(archivo)
    if pdf is None:
        raise HTTPException(status_code=422, detail="El documento debe ser un PDF válido")
    _, clase, titulo = pieza
    for viejo in [documento for documento in list(fila.documentos) if documento.clase == clase]:
        ruta = carpeta_solicitud(fila.id) / viejo.ruta
        if ruta.is_file():
            ruta.unlink()
        db.delete(viejo)
    db.flush()
    guardar_archivo(fila.id, pdf[0], pdf[1], clase, titulo, quien["id"], db)
    fila.informe_marca = ""
    fila.informe_correccion = ""
    respuesta = _respuesta(fila, quien, db)
    db.commit()
    return respuesta


@router.post("/solicitudes/{solicitud_id}/aviso")
def guardar_aviso(solicitud_id: int, fecha: str = Form(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"solicitante"})
    fila = fila_de(db, solicitud_id)
    if fila is None or fila.cuenta_id != quien["id"] or not en_periodo(fila) or fila.estado in {"cerrada", "archivada"}:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if not periodo_de(fila.programa).aviso:
        raise HTTPException(status_code=422, detail="En este programa el informe final es el aviso de término")
    fila.aviso_termino = _fecha(fecha)
    respuesta = _respuesta(fila, quien, db)
    db.commit()
    return respuesta
