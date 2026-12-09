import re
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.actor import actor, exige
from app.db import sesion
from app.geometria import carpeta_solicitud
from app.modelos import Compromiso, ContratoExpediente, DocumentoSolicitud, Solicitud
from app.nombres import uniformar_nombres
from app.solicitudes import INFORME, VERIFICACION, marcar, pide_clabe, piezas_anexo, puede_ver, serializar

router = APIRouter(prefix="/interno/v1", tags=["formalizacion"])
CARGA = (
    selectinload(Solicitud.personas),
    selectinload(Solicitud.documentos),
    selectinload(Solicitud.refrendos),
    selectinload(Solicitud.resolucion),
    selectinload(Solicitud.contrato).selectinload(ContratoExpediente.compromisos),
    selectinload(Solicitud.entregas),
    selectinload(Solicitud.quejas),
)


def acceso_finanzas(quien: dict):
    exige(quien, {"administracion_finanzas"})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


def acceso_seguimiento(quien: dict):
    exige(quien, {"seguimiento"})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


def fila_de(db: Session, solicitud_id: int) -> Solicitud | None:
    return db.scalar(select(Solicitud).options(*CARGA).where(Solicitud.id == solicitud_id))


def es_beneficiaria(fila: Solicitud) -> bool:
    return fila.resolucion is not None and fila.resolucion.resultado == "aprobada"


def leer_pdf(archivo: UploadFile | None) -> tuple[bytes, str] | None:
    if archivo is None or not (archivo.filename or "").strip():
        return None
    contenido = archivo.file.read(20 * 1024 * 1024 + 1)
    if len(contenido) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="El archivo pasa de 20 MB")
    if not (archivo.filename or "").lower().endswith(".pdf") or not contenido.startswith(b"%PDF-"):
        raise HTTPException(status_code=422, detail="La evidencia debe ser un PDF válido")
    return contenido, (archivo.filename or "contrato.pdf")[:240]


def guardar_archivo(solicitud_id: int, contenido: bytes, nombre: str, clase: str, titulo: str, quien_id: int, db: Session) -> DocumentoSolicitud:
    ruta = f"{uuid4().hex}.pdf"
    (carpeta_solicitud(solicitud_id) / ruta).write_bytes(contenido)
    documento = DocumentoSolicitud(solicitud_id=solicitud_id, clase=clase, nombre=nombre, titulo=titulo, subido_por=quien_id, ruta=ruta)
    db.add(documento)
    db.flush()
    return documento


def renglones(textos: list[str]) -> list[str]:
    limpios = [texto.strip() for texto in textos if texto.strip()]
    if not limpios or len(limpios) > 30 or any(len(texto) > 240 for texto in limpios):
        raise HTTPException(status_code=422, detail="Escribe al menos un compromiso, de hasta 240 caracteres")
    return limpios


@router.get("/finanzas/solicitudes")
def bandeja_finanzas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_finanzas(quien)
    filas = db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).all()
    return [{**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante} for fila in filas if puede_ver(fila, quien)]


@router.get("/finanzas/solicitudes/{solicitud_id}")
def detalle_finanzas(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_finanzas(quien)
    fila = fila_de(db, solicitud_id)
    if fila is None or not puede_ver(fila, quien):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}


def _clabe_de(fila: Solicitud, texto: str, formalizado: str) -> str:
    if not pide_clabe(fila):
        return ""
    digitos = "".join(caracter for caracter in texto if caracter.isdigit())
    if not digitos and fila.contrato is not None:
        digitos = fila.contrato.clabe or ""
    if digitos and not re.fullmatch(r"\d{18}", digitos):
        raise HTTPException(status_code=422, detail="La CLABE tiene 18 dígitos")
    if formalizado == "si" and not re.fullmatch(r"\d{18}", digitos):
        raise HTTPException(status_code=422, detail="La CLABE tiene 18 dígitos")
    return digitos


def _pieza_nueva(fila: Solicitud, clave: str, clase: str, archivo: UploadFile | None, quien_id: int, db: Session) -> bool:
    pdf = leer_pdf(archivo)
    if pdf is None:
        return any(documento.clase == clase for documento in fila.documentos)
    for viejo in [documento for documento in list(fila.documentos) if documento.clase == clase]:
        ruta = carpeta_solicitud(fila.id) / viejo.ruta
        if ruta.is_file():
            ruta.unlink()
        db.delete(viejo)
    db.flush()
    guardar_archivo(fila.id, pdf[0], pdf[1], clase, "", quien_id, db)
    return True


@router.post("/finanzas/solicitudes/{solicitud_id}/contrato", status_code=201)
def guardar_contrato(solicitud_id: int, formalizado: str = Form(...), compromisos: list[str] = Form(...),
                     clabe: str = Form(""), archivo: UploadFile | None = File(None),
                     metas: UploadFile | None = File(None), cuenta: UploadFile | None = File(None),
                     anexo: UploadFile | None = File(None), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_finanzas(quien)
    if formalizado not in {"si", "no"}:
        raise HTTPException(status_code=422, detail="Indica si el contrato quedó formalizado")
    fila = db.scalar(select(Solicitud).options(*CARGA).where(Solicitud.id == solicitud_id).with_for_update())
    if fila is None or not puede_ver(fila, quien) or not es_beneficiaria(fila):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if fila.contrato is not None and fila.contrato.formalizado:
        raise HTTPException(status_code=409, detail="El contrato ya quedó formalizado")
    textos = renglones(compromisos)
    pdf = leer_pdf(archivo)
    if pdf is None and (fila.contrato is None or fila.contrato.documento_id is None):
        raise HTTPException(status_code=422, detail="La evidencia debe ser un PDF válido")
    digitos = _clabe_de(fila, clabe, formalizado)
    cargas = {"metas": metas, "cuenta": cuenta, "anexo": anexo}
    if formalizado == "si":
        for clave, clase, titulo in piezas_anexo(fila):
            llega = cargas.get(clave)
            ya = any(documento.clase == clase for documento in fila.documentos)
            if not ya and (llega is None or not (llega.filename or "").strip()):
                raise HTTPException(status_code=422, detail=f"Falta {titulo}")
    try:
        contrato = fila.contrato
        if pdf is not None:
            documento = guardar_archivo(solicitud_id, pdf[0], pdf[1], "contrato", "Contrato firmado", quien["id"], db)
            if contrato is None:
                contrato = ContratoExpediente(solicitud_id=solicitud_id, documento_id=documento.id, formalizado=False, usuario_id=quien["id"])
                db.add(contrato)
                db.flush()
            else:
                contrato.documento_id = documento.id
        if contrato is None:
            raise HTTPException(status_code=422, detail="La evidencia debe ser un PDF válido")
        for viejo in list(contrato.compromisos):
            db.delete(viejo)
        db.flush()
        contrato.compromisos = [Compromiso(contrato_id=contrato.id, orden=orden, texto=texto, marcado=False) for orden, texto in enumerate(textos)]
        db.flush()
        db.expire(contrato, ["compromisos"])
        contrato.formalizado = formalizado == "si"
        contrato.clabe = digitos
        contrato.usuario_id = quien["id"]
        for clave, clase, _titulo in piezas_anexo(fila):
            _pieza_nueva(fila, clave, clase, cargas.get(clave), quien["id"], db)
        if contrato.formalizado:
            fila.estado = "formalizada"
        marcar(fila, quien)
        db.flush()
        db.expire(fila, ["documentos", "contrato"])
        fila = fila_de(db, solicitud_id)
        uniformar_nombres(fila)
        respuesta = serializar(fila, quien)
        db.commit()
        return respuesta
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(status_code=409, detail="El contrato ya quedó registrado") from exc
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise


@router.get("/seguimiento/solicitudes")
def bandeja_seguimiento(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    filas = db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).all()
    return [{**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante} for fila in filas if puede_ver(fila, quien)]


@router.get("/seguimiento/solicitudes/{solicitud_id}")
def detalle_seguimiento(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    fila = fila_de(db, solicitud_id)
    if fila is None or not puede_ver(fila, quien):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}


@router.post("/seguimiento/compromisos/{compromiso_id}")
def marcar_compromiso(compromiso_id: int, marcado: str = Form(...), archivo: UploadFile | None = File(None),
                      db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    if marcado not in {"si", "no"}:
        raise HTTPException(status_code=422, detail="Indica si el compromiso lleva marca de avance")
    compromiso = db.scalar(select(Compromiso).where(Compromiso.id == compromiso_id))
    if compromiso is None:
        raise HTTPException(status_code=404, detail="El compromiso no existe")
    fila = fila_de(db, compromiso.contrato.solicitud_id)
    if fila is None or not puede_ver(fila, quien) or fila.contrato is None or not fila.contrato.formalizado:
        raise HTTPException(status_code=404, detail="El compromiso no existe")
    if archivo is not None and (archivo.filename or "").strip():
        raise HTTPException(status_code=422, detail="El compromiso no lleva archivo")
    compromiso.marcado = marcado == "si"
    compromiso.marcado_por = quien["id"]
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos", "contrato"])
    fila = fila_de(db, fila.id)
    uniformar_nombres(fila)
    respuesta = serializar(fila, quien)
    db.commit()
    return respuesta


@router.post("/seguimiento/solicitudes/{solicitud_id}/verificacion")
def guardar_verificacion(solicitud_id: int, clave: str = Form(...), archivo: UploadFile | None = File(None),
                         db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    fila = fila_de(db, solicitud_id)
    if fila is None or not puede_ver(fila, quien) or fila.contrato is None or not fila.contrato.formalizado:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    pieza = next((item for item in VERIFICACION.get(fila.programa, ()) if item[0] == clave), None)
    if pieza is None:
        raise HTTPException(status_code=422, detail="Ese archivo no corresponde a este programa")
    pdf = leer_pdf(archivo)
    if pdf is None:
        raise HTTPException(status_code=422, detail="La evidencia debe ser un PDF válido")
    _, clase, titulo = pieza
    for viejo in [documento for documento in list(fila.documentos) if documento.clase == clase]:
        ruta = carpeta_solicitud(fila.id) / viejo.ruta
        if ruta.is_file():
            ruta.unlink()
        db.delete(viejo)
    db.flush()
    guardar_archivo(fila.id, pdf[0], pdf[1], clase, titulo, quien["id"], db)
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    fila = fila_de(db, fila.id)
    uniformar_nombres(fila)
    respuesta = {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}
    db.commit()
    return respuesta


def _pieza_informe(fila: Solicitud, clave: str) -> tuple[str, str, str]:
    pieza = next((item for item in INFORME.get(fila.programa, ()) if item[0] == clave), None)
    if pieza is None:
        raise HTTPException(status_code=422, detail="Ese archivo no corresponde a este programa")
    return pieza


def _informe_completo(fila: Solicitud) -> bool:
    piezas = INFORME.get(fila.programa, ())
    clases = {documento.clase for documento in fila.documentos}
    return bool(piezas) and all(clase in clases for _, clase, _ in piezas)


@router.post("/solicitudes/{solicitud_id}/informe")
def guardar_informe(solicitud_id: int, clave: str = Form(...), archivo: UploadFile | None = File(None),
                    db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"solicitante"})
    fila = fila_de(db, solicitud_id)
    if fila is None or fila.cuenta_id != quien["id"]:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if fila.contrato is None or not fila.contrato.formalizado:
        raise HTTPException(status_code=422, detail="Sin contrato formalizado no se entrega el informe")
    _, clase, titulo = _pieza_informe(fila, clave)
    pdf = leer_pdf(archivo)
    if pdf is None:
        raise HTTPException(status_code=422, detail="La evidencia debe ser un PDF válido")
    for viejo in [documento for documento in list(fila.documentos) if documento.clase == clase]:
        ruta = carpeta_solicitud(fila.id) / viejo.ruta
        if ruta.is_file():
            ruta.unlink()
        db.delete(viejo)
    db.flush()
    guardar_archivo(fila.id, pdf[0], pdf[1], clase, titulo, quien["id"], db)
    fila.informe_marca = ""
    fila.informe_correccion = ""
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    fila = fila_de(db, fila.id)
    uniformar_nombres(fila)
    respuesta = serializar(fila, quien)
    db.commit()
    return respuesta


@router.post("/seguimiento/solicitudes/{solicitud_id}/informe")
def marcar_informe(solicitud_id: int, marca: str = Form(...), correccion: str = Form(""),
                   db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    if marca not in {"aprobado", "pendiente"}:
        raise HTTPException(status_code=422, detail="La marca del informe es aprobado o pendiente")
    fila = fila_de(db, solicitud_id)
    if fila is None or not puede_ver(fila, quien) or fila.contrato is None or not fila.contrato.formalizado:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if not _informe_completo(fila):
        raise HTTPException(status_code=422, detail="Falta un archivo del informe")
    texto = " ".join(correccion.split())
    if marca == "pendiente":
        if not texto:
            raise HTTPException(status_code=422, detail="Falta la corrección del informe")
        if len(texto) > 500:
            raise HTTPException(status_code=422, detail="La corrección del informe admite 500 caracteres")
    fila.informe_marca = marca
    fila.informe_correccion = texto if marca == "pendiente" else ""
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    fila = fila_de(db, fila.id)
    respuesta = {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}
    db.commit()
    return respuesta
