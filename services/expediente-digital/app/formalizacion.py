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
from app.solicitudes import INFORME, VERIFICACION, dictamenes_listos, es_navidad, marcar, pide_clabe, piezas_anexo, puede_ver, serializar
from app.superficie import numero_superficie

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


@router.get("/finanzas/pagos")
def datos_pago(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_finanzas(quien)
    filas = db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).all()
    return [lectura_adhesion(fila) for fila in filas if _documento(fila, CLASE_CONTRATO) is not None and fila.resolucion is not None and fila.resolucion.resultado == "aprobada"]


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


def _pieza_nueva(fila: Solicitud, clave: str, clase: str, archivo: UploadFile | None, quien_id: int, db: Session, titulo: str = "") -> bool:
    pdf = leer_pdf(archivo)
    if pdf is None:
        return any(documento.clase == clase for documento in fila.documentos)
    for viejo in [documento for documento in list(fila.documentos) if documento.clase == clase]:
        ruta = carpeta_solicitud(fila.id) / viejo.ruta
        if ruta.is_file():
            ruta.unlink()
        db.delete(viejo)
    db.flush()
    guardar_archivo(fila.id, pdf[0], pdf[1], clase, titulo, quien_id, db)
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


MESES = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
CLASE_CONTRATO = "contrato_adhesion"
BANCOS = {
    "Afirme", "Banca Mifel", "Banco Azteca", "Banco del Bajío", "Banco del Bienestar", "BanCoppel",
    "Banorte", "Banregio", "BBVA México", "Citibanamex", "Compartamos", "HSBC", "Inbursa", "Nu México",
    "Santander", "Scotiabank",
}
ANEXOS_ADHESION = {
    "CC": ("metas", "metas_520_b", "FO-PB-520-B. Propuesta de actividades que permitan mantener o incrementar los almacenes de carbono"),
    "PSA": ("metas", "metas_520_a", "FO-PB-520 A. Aplicación de los recursos asignados al pago por servicios ambientales hidrológicos del Estado de México"),
    "MFS": ("asesor", "contrato_asesor", "Contrato con el asesor o la certificadora"),
}


def acceso_tecnica(quien: dict):
    exige(quien, {"area_tecnica"})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


def _asignada(fila: Solicitud):
    registro = dict(fila.validacion_superficie or {})
    actual = dict(registro.get("dictamen_superficie") or {})
    return numero_superficie(actual.get("superficie_asignada"))


def _hectareas(fila: Solicitud):
    asignada = _asignada(fila)
    if asignada is not None:
        return asignada
    return numero_superficie(fila.superficie_ha)


def _falta_proyecto(fila: Solicitud) -> bool:
    if fila.programa != "RHF":
        return False
    asignada = _asignada(fila)
    pedida = numero_superficie(fila.superficie_ha)
    if asignada is None or pedida is None or asignada >= pedida:
        return False
    return not any(documento.clase == "proyecto_tecnico_ajustado" for documento in fila.documentos)


def _beneficiaria(fila: Solicitud) -> bool:
    return fila.estado in {"resuelta", "formalizada"} and fila.resolucion is not None and fila.resolucion.resultado == "aprobada"


def _pendiente(fila: Solicitud) -> bool:
    if fila.estado != "resuelta" or fila.resolucion is None or fila.resolucion.resultado != "aprobada":
        return False
    if fila.contrato is not None and fila.contrato.formalizado:
        return False
    return not any(documento.clase == CLASE_CONTRATO for documento in fila.documentos)


def _piezas_adhesion(fila: Solicitud) -> list[tuple[str, str, str]]:
    piezas = [("archivo", CLASE_CONTRATO, "Contrato de adhesión")]
    extra = ANEXOS_ADHESION.get(fila.programa)
    if extra:
        piezas.append(extra)
    if pide_clabe(fila):
        piezas.append(("documento_bancario", "documento_bancario", "Documento bancario"))
    return piezas


def _documento(fila: Solicitud, clase: str) -> DocumentoSolicitud | None:
    return next((documento for documento in fila.documentos if documento.clase == clase), None)


def _fecha(valor) -> str:
    return f"{valor.day} {MESES[valor.month - 1]} {valor.year}"


def _plazo(fila: Solicitud) -> str:
    fecha = fila.resolucion.fecha_resolucion if fila.resolucion is not None else None
    if fila.programa == "CC" and fecha is not None:
        return f"Diez días hábiles desde la publicación del {_fecha(fecha)}."
    if fila.programa == "PSA" and fecha is not None:
        return f"Diez días hábiles desde la publicación del {_fecha(fecha)}. En una reasignación, el último día hábil de septiembre de 2026."
    if fila.programa == "RHF":
        return "Diez días hábiles desde el aviso de que ya hay recurso."
    if fila.programa == "PS":
        return "Diez días hábiles desde la publicación de resultados."
    if fila.programa == "MFS":
        return "Después de la lista y antes del primer pago, hasta el 15 de julio de 2026."
    return ""


def _hechos(fila: Solicitud) -> str:
    superficie = _hectareas(fila)
    partes = [fila.nombre_predio or "Sin predio"]
    if superficie is not None:
        partes.append(f"{superficie:g} ha")
    partes.append("Beneficiaria")
    if fila.resolucion is not None:
        partes.append(f"Publicada el {_fecha(fila.resolucion.fecha_resolucion)}")
    partes.append(f"Firma en persona en la delegación de {fila.delegacion}")
    texto = " · ".join(partes) + "."
    if fila.programa == "CC" and superficie is not None and superficie > 5:
        texto += " La superficie asignada es mayor a 5 ha: el primer pago es del 70 % y el resto queda después del cumplimiento."
    elif fila.programa == "CC" and superficie is not None:
        texto += " La superficie asignada es de hasta 5 ha: el pago es del 100 % después de la firma."
    elif fila.programa == "PSA":
        texto += " El pago es con cheque nominativo."
    elif es_navidad(fila):
        texto += " El apoyo es planta y asesoría."
    return texto


def _adhesion(fila: Solicitud) -> str:
    if _falta_proyecto(fila):
        return "falta_proyecto"
    if _documento(fila, CLASE_CONTRATO) is not None:
        return "en_expediente"
    return "pendiente"


def _instrumento(fila: Solicitud) -> str:
    documento = _documento(fila, CLASE_CONTRATO)
    if documento is not None and "convenio" in (documento.titulo or "").lower():
        return "convenio"
    return "adhesion"


def lectura_adhesion(fila: Solicitud) -> dict:
    piezas = []
    for clave, clase, titulo in _piezas_adhesion(fila):
        documento = _documento(fila, clase)
        if clase == CLASE_CONTRATO and _instrumento(fila) == "convenio":
            titulo = "Convenio de concertación"
        piezas.append({"clave": clave, "titulo": titulo, "documento_id": documento.id if documento else None, "nombre": documento.nombre if documento else ""})
    return {
        "id": fila.id,
        "folio": fila.folio or "",
        "nombre_solicitante": fila.nombre_solicitante,
        "nombre_predio": fila.nombre_predio or "",
        "programa": fila.programa,
        "delegacion": fila.delegacion,
        "es_navidad": es_navidad(fila),
        "plazo": _plazo(fila),
        "hechos": _hechos(fila),
        "adhesion": _adhesion(fila),
        "instrumento": _instrumento(fila),
        "pide_clabe": pide_clabe(fila),
        "banco": (fila.datos_bancarios or {}).get("banco", ""),
        "cuenta": (fila.datos_bancarios or {}).get("cuenta", ""),
        "clabe": (fila.datos_bancarios or {}).get("clabe", ""),
        "piezas": piezas,
    }


def _fuera(filas: list[Solicitud]) -> dict:
    publicadas = {fila.convocatoria_id for fila in filas if fila.resolucion is not None}
    espera = no_factibles = sin_dictamen = 0
    for fila in filas:
        if fila.convocatoria_id not in publicadas:
            continue
        if fila.resolucion is not None and fila.resolucion.resultado == "lista_espera":
            espera += 1
        elif fila.resolucion is not None and fila.resolucion.resultado == "no_aprobada":
            no_factibles += 1
        elif fila.resolucion is None and fila.estado in {"enviada", "subsanacion", "recibida", "dictaminada_juridico", "dictaminada_tecnico"} and not dictamenes_listos(fila):
            sin_dictamen += 1
    return {"espera": espera, "no_factibles": no_factibles, "sin_dictamen": sin_dictamen}


def _exigir_beneficiaria(fila: Solicitud | None) -> Solicitud:
    if fila is None or not _beneficiaria(fila):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return fila


@router.get("/tecnica/adhesion")
def bandeja_adhesion(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_tecnica(quien)
    filas = db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).all()
    return {"filas": [lectura_adhesion(fila) for fila in filas if _pendiente(fila)], "fuera": _fuera(filas)}


@router.get("/tecnica/adhesion/{solicitud_id}")
def detalle_adhesion(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_tecnica(quien)
    return lectura_adhesion(_exigir_beneficiaria(fila_de(db, solicitud_id)))


def _datos_bancarios(fila: Solicitud, banco: str, cuenta: str, clabe: str) -> dict | None:
    if not pide_clabe(fila):
        return None
    nombre = " ".join(banco.split())
    numero = "".join(caracter for caracter in cuenta if caracter.isdigit())
    digitos = "".join(caracter for caracter in clabe if caracter.isdigit())
    if nombre not in BANCOS:
        raise HTTPException(status_code=422, detail="Elige el banco")
    if not numero or len(numero) > 20:
        raise HTTPException(status_code=422, detail="El número de cuenta es el de ese banco")
    if not re.fullmatch(r"\d{18}", digitos):
        raise HTTPException(status_code=422, detail="La CLABE tiene 18 dígitos")
    return {"banco": nombre, "cuenta": numero, "clabe": digitos}


@router.post("/tecnica/adhesion/{solicitud_id}", status_code=201)
def guardar_adhesion(solicitud_id: int, instrumento: str = Form("adhesion"), archivo: UploadFile | None = File(None),
                     metas: UploadFile | None = File(None), asesor: UploadFile | None = File(None),
                     documento_bancario: UploadFile | None = File(None), banco: str = Form(""),
                     cuenta: str = Form(""), clabe: str = Form(""),
                     db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_tecnica(quien)
    fila = db.scalar(select(Solicitud).options(*CARGA).where(Solicitud.id == solicitud_id).with_for_update())
    fila = _exigir_beneficiaria(fila)
    if fila.estado != "resuelta" or (fila.contrato is not None and fila.contrato.formalizado):
        raise HTTPException(status_code=409, detail="El contrato ya quedó formalizado")
    if _falta_proyecto(fila):
        raise HTTPException(status_code=409, detail="El contrato espera el proyecto técnico ajustado")
    if _documento(fila, CLASE_CONTRATO) is not None:
        raise HTTPException(status_code=409, detail="El contrato ya está en el expediente")
    if fila.programa == "PSA" and instrumento not in {"adhesion", "convenio"}:
        raise HTTPException(status_code=422, detail="El instrumento es contrato de adhesión o convenio de concertación")
    titulo_contrato = "Convenio de concertación" if fila.programa == "PSA" and instrumento == "convenio" else "Contrato de adhesión"
    cargas = {"archivo": archivo, "metas": metas, "asesor": asesor, "documento_bancario": documento_bancario}
    for clave, clase, titulo in _piezas_adhesion(fila):
        llega = cargas.get(clave)
        if not any(documento.clase == clase for documento in fila.documentos) and (llega is None or not (llega.filename or "").strip()):
            raise HTTPException(status_code=422, detail=f"Falta {titulo}")
    bancarios = _datos_bancarios(fila, banco, cuenta, clabe)
    try:
        for clave, clase, titulo in _piezas_adhesion(fila):
            _pieza_nueva(fila, clave, clase, cargas.get(clave), quien["id"], db, titulo_contrato if clase == CLASE_CONTRATO else titulo)
        documento = db.scalar(select(DocumentoSolicitud).where(DocumentoSolicitud.solicitud_id == fila.id, DocumentoSolicitud.clase == CLASE_CONTRATO))
        if documento is not None:
            documento.titulo = titulo_contrato
        if bancarios is not None:
            bancario = db.scalar(select(DocumentoSolicitud).where(DocumentoSolicitud.solicitud_id == fila.id, DocumentoSolicitud.clase == "documento_bancario"))
            fila.datos_bancarios = {**bancarios, "documento_id": bancario.id if bancario is not None else None}
        marcar(fila, quien)
        db.flush()
        db.expire(fila, ["documentos"])
        fila = fila_de(db, solicitud_id)
        respuesta = lectura_adhesion(fila)
        db.commit()
        return respuesta
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
