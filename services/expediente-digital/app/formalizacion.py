import re
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.actor import actor, exige
from app.db import sesion
from app.integraciones.formalizacion import Condiciones, condiciones_adhesion, fecha_publicacion, validar_compromisos
from app.geometria import carpeta_solicitud
from app.modelos import Compromiso, ContratoExpediente, DocumentoSolicitud, Solicitud
from app.persistencia.solicitudes import CARGA, fila_de
from app.nombres import uniformar_nombres
from app.general.periodo import BANCOS, CLASE_CONTRATO, beneficiaria_activa, en_periodo
from app.general.superficie import hectareas, numero_superficie, superficie_asignada
from app.programas.periodo import es_navidad, paquete_listo, periodo_de, pide_clabe, piezas_anexo
from app.integraciones.dictaminacion import situaciones
from app.solicitudes import marcar, puede_ver, serializar

router = APIRouter(prefix="/interno/v1", tags=["formalizacion"])


def acceso_finanzas(quien: dict):
    exige(quien, {"administracion_finanzas"})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


def acceso_seguimiento(quien: dict):
    exige(quien, {"seguimiento"})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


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


@router.get("/finanzas/pagos")
def datos_pago(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_finanzas(quien)
    filas = db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).all()
    visibles = [fila for fila in filas if _documento(fila, CLASE_CONTRATO) is not None
                and fila.resolucion is not None and fila.resolucion.resultado == "aprobada"]
    return lecturas_adhesion(visibles)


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
    textos = validar_compromisos(compromisos)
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
    return [resumen_periodo(fila) for fila in filas if en_periodo(fila)]


@router.get("/seguimiento/solicitudes/{solicitud_id}")
def detalle_seguimiento(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    fila = fila_de(db, solicitud_id)
    if fila is None or not en_periodo(fila) or fila.estado in {"cerrada", "archivada"}:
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


def resumen_periodo(fila: Solicitud) -> dict:
    periodo = serializar(fila)["periodo"]
    return {
        "id": fila.id,
        "folio": fila.folio or "",
        "nombre_solicitante": fila.nombre_solicitante,
        "nombre_predio": fila.nombre_predio or "",
        "programa": fila.programa,
        "delegacion": fila.delegacion,
        "visitas": len(periodo["visitas"]),
        "marca": periodo["marca"],
        "paquete": periodo["paquete"],
        "reintegro": bool(periodo.get("reintegro")),
        "navidad": periodo["navidad"],
        "estado": periodo["marca"] or ("listo" if periodo["paquete"] else "abierto"),
    }


def _pieza_informe(fila: Solicitud, clave: str) -> tuple[str, str, str]:
    pieza = next((item for item in periodo_de(fila.programa).informe if item[0] == clave), None)
    if pieza is None:
        raise HTTPException(status_code=422, detail="Ese archivo no corresponde a este programa")
    return pieza


def _informe_completo(fila: Solicitud) -> bool:
    piezas = periodo_de(fila.programa).informe
    clases = {documento.clase for documento in fila.documentos}
    return bool(piezas) and all(clase in clases for _, clase, _ in piezas)


@router.post("/solicitudes/{solicitud_id}/informe")
def guardar_informe(solicitud_id: int, clave: str = Form(...), archivo: UploadFile | None = File(None),
                    db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"solicitante"})
    fila = fila_de(db, solicitud_id)
    if fila is None or fila.cuenta_id != quien["id"]:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if not en_periodo(fila) or fila.estado in {"cerrada", "archivada"}:
        raise HTTPException(status_code=422, detail="El expediente todavía no está en seguimiento")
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
    if marca not in {"completo", "pendiente"}:
        raise HTTPException(status_code=422, detail="La marca del paquete es completo o pendiente")
    fila = fila_de(db, solicitud_id)
    if fila is None or not en_periodo(fila):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if marca == "completo" and not paquete_listo(fila):
        if any(visita.resultado == "incumplimiento" for visita in fila.visitas):
            raise HTTPException(status_code=422, detail="El hallazgo de la delegación está en reintegro. Este programa no se marca completo.")
        raise HTTPException(status_code=422, detail="Falta el cierre de este programa")
    fila.informe_marca = marca
    fila.informe_correccion = ""
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    fila = fila_de(db, fila.id)
    respuesta = {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}
    db.commit()
    return respuesta


def acceso_tecnica(quien: dict):
    exige(quien, {"area_tecnica"})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


def _falta_proyecto(fila: Solicitud) -> bool:
    if not periodo_de(fila.programa).ajuste_proyecto:
        return False
    asignada = superficie_asignada(fila)
    pedida = numero_superficie(fila.superficie_ha)
    if asignada is None or pedida is None or asignada >= pedida:
        return False
    return not any(documento.clase == "proyecto_tecnico_ajustado" for documento in fila.documentos)


def _pendiente(fila: Solicitud) -> bool:
    if fila.estado != "resuelta" or fila.resolucion is None or fila.resolucion.resultado != "aprobada":
        return False
    if fila.contrato is not None and fila.contrato.formalizado:
        return False
    return not any(documento.clase == CLASE_CONTRATO for documento in fila.documentos)


def _piezas_adhesion(fila: Solicitud) -> list[tuple[str, str, str]]:
    piezas = [("archivo", CLASE_CONTRATO, "Contrato de adhesión")]
    extra = periodo_de(fila.programa).adhesion
    if extra:
        piezas.append(extra)
    if _falta_proyecto(fila):
        piezas.append(("proyecto", "proyecto_tecnico_ajustado", "PTRFI ajustado"))
    if pide_clabe(fila):
        piezas.append(("documento_bancario", "documento_bancario", "Documento bancario"))
    return piezas


def _documento(fila: Solicitud, clase: str) -> DocumentoSolicitud | None:
    return next((documento for documento in fila.documentos if documento.clase == clase), None)


def _hechos(fila: Solicitud, condicion: Condiciones) -> str:
    superficie = hectareas(fila)
    partes = [fila.nombre_predio or "Sin predio"]
    if superficie is not None:
        partes.append(f"{superficie:g} ha")
    partes.append("Beneficiaria")
    if fila.resolucion is not None:
        partes.append(f"Publicada el {fecha_publicacion(fila.resolucion.fecha_resolucion)}")
    partes.append(f"Firma en persona en la delegación de {fila.delegacion}")
    texto = " · ".join(partes) + "."
    return texto + condicion.nota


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


def lecturas_adhesion(filas: list[Solicitud]) -> list[dict]:
    condiciones = condiciones_adhesion(filas)
    return [lectura_adhesion(fila, condiciones[fila.id]) for fila in filas]


def lectura_adhesion(fila: Solicitud, condicion: Condiciones) -> dict:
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
        "plazo": condicion.plazo,
        "hechos": _hechos(fila, condicion),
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
    pendientes = situaciones(f for f in filas if f.convocatoria_id in publicadas and f.resolucion is None)
    espera = no_factibles = sin_dictamen = 0
    for fila in filas:
        if fila.convocatoria_id not in publicadas:
            continue
        if fila.resolucion is not None and fila.resolucion.resultado == "lista_espera":
            espera += 1
        elif fila.resolucion is not None and fila.resolucion.resultado == "no_aprobada":
            no_factibles += 1
        elif fila.resolucion is None and fila.estado in {"enviada", "subsanacion", "recibida", "dictaminada_juridico", "dictaminada_tecnico"} and not pendientes[fila.id].listos:
            sin_dictamen += 1
    return {"espera": espera, "no_factibles": no_factibles, "sin_dictamen": sin_dictamen}


def _exigir_beneficiaria(fila: Solicitud | None) -> Solicitud:
    if fila is None or not beneficiaria_activa(fila):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return fila


@router.get("/tecnica/adhesion")
def bandeja_adhesion(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_tecnica(quien)
    filas = db.scalars(select(Solicitud).options(*CARGA).order_by(Solicitud.id.desc())).all()
    return {"filas": lecturas_adhesion([fila for fila in filas if _pendiente(fila)]), "fuera": _fuera(filas)}


@router.get("/tecnica/adhesion/{solicitud_id}")
def detalle_adhesion(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_tecnica(quien)
    return lecturas_adhesion([_exigir_beneficiaria(fila_de(db, solicitud_id))])[0]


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
                     proyecto: UploadFile | None = File(None),
                     documento_bancario: UploadFile | None = File(None), banco: str = Form(""),
                     cuenta: str = Form(""), clabe: str = Form(""),
                     db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_tecnica(quien)
    fila = db.scalar(select(Solicitud).options(*CARGA).where(Solicitud.id == solicitud_id).with_for_update())
    fila = _exigir_beneficiaria(fila)
    if fila.estado != "resuelta" or (fila.contrato is not None and fila.contrato.formalizado):
        raise HTTPException(status_code=409, detail="El contrato ya quedó formalizado")
    if _documento(fila, CLASE_CONTRATO) is not None:
        raise HTTPException(status_code=409, detail="El contrato ya está en el expediente")
    condicion = condiciones_adhesion([fila], instrumento)[fila.id]
    titulo_contrato = condicion.titulo
    cargas = {"archivo": archivo, "metas": metas, "asesor": asesor, "proyecto": proyecto, "documento_bancario": documento_bancario}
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
        respuesta = lectura_adhesion(fila, condicion)
        db.commit()
        return respuesta
    except HTTPException:
        db.rollback()
        raise
    except Exception:
        db.rollback()
        raise
