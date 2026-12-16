import base64
from datetime import date, datetime
from pathlib import Path

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, selectinload

from app.actor import actor, exige
from app.archivos import borrar_carpeta, guardar, guardar_bytes, guardar_listas, leer_listas, ruta_absoluta
from app.db import sesion
from app.contratos import ConvocatoriaCambio, ConvocatoriaEntrada, ListasPublicadasEntrada
from app.general.listas import historico, listar_versiones
from app.general.publicacion import lectura, validar_anexo, validar_fechas, validar_programas, validar_publicacion, validar_tipo
from app.programas import CATALOGO, programa_de
from app.modelos import Anexo, Convocatoria, ConvocatoriaPrograma, DocumentoPedido

router = APIRouter(prefix="/interno/v1", tags=["convocatorias"])


def carga(db: Session, convocatoria_id: int) -> Convocatoria | None:
    return db.scalar(
        select(Convocatoria)
        .options(
            selectinload(Convocatoria.programas),
            selectinload(Convocatoria.documentos),
            selectinload(Convocatoria.anexos),
        )
        .where(Convocatoria.id == convocatoria_id)
    )


def serializar(fila: Convocatoria, dia: date | None = None) -> dict:
    datos = {
        "id": fila.id,
        "titulo": fila.titulo,
        "texto": fila.texto,
        "vigencia_inicio": fila.vigencia_inicio.isoformat(),
        "vigencia_fin": fila.vigencia_fin.isoformat(),
        "tipo": fila.tipo,
        "estado": fila.estado,
        "tiene_pdf": bool(fila.ruta_pdf),
        "tiene_reglas": bool(fila.ruta_reglas),
        "programas": [
            {"clave": item.programa, "nombre": programa_de(item.programa).nombre}
            for item in fila.programas
        ],
        "documentos": [documento.nombre for documento in fila.documentos],
        "creado_en": fila.creado_en.isoformat() if fila.creado_en else None,
        "creado_por": fila.creado_por,
        "modificado_en": fila.modificado_en.isoformat() if fila.modificado_en else None,
        "modificado_por": fila.modificado_por,
        "anexos": [
            {
                "id": anexo.id,
                "nombre": anexo.nombre,
                "tipo": anexo.tipo,
                "programa": anexo.programa,
                "nombre_programa": programa_de(anexo.programa).nombre if anexo.programa else None,
            }
            for anexo in fila.anexos
            if anexo.tipo == "material"
        ],
        "resultado": _resultado(fila),
        "listas": listar_versiones(leer_listas(fila.id)),
    }
    if dia is not None:
        datos["lectura"] = lectura(fila.estado, fila.vigencia_inicio, fila.vigencia_fin, dia)
    return datos


def _resultado(fila: Convocatoria) -> dict | None:
    anexo = next((item for item in reversed(list(fila.anexos)) if item.tipo == "resultado" and item.origen == "comite" and not item.programa), None)
    if anexo is None:
        return None
    return {"id": anexo.id, "nombre": anexo.nombre}


def administra(quien: dict) -> bool:
    return quien["clase"] == "personal" and quien["puesto"] == "convocatorias"


def visible(fila: Convocatoria, quien: dict) -> bool:
    if administra(quien) or quien.get("puesto") == "super_admin":
        return True
    return fila.estado == "publicada"


def marcar(fila: Convocatoria, quien: dict, alta: bool = False) -> None:
    if alta:
        fila.creado_por = quien["id"] or None
    fila.modificado_por = quien["id"] or None
    fila.modificado_en = datetime.utcnow()


def exigir_programa_libre(db: Session, claves: list[str], excepto: int | None = None) -> None:
    if not claves:
        return
    consulta = select(ConvocatoriaPrograma.programa).where(ConvocatoriaPrograma.programa.in_(claves))
    if excepto is not None:
        consulta = consulta.where(ConvocatoriaPrograma.convocatoria_id != excepto)
    clave = db.scalar(consulta)
    if clave:
        raise HTTPException(status_code=422, detail=f"Ya existe una convocatoria de {programa_de(clave).nombre}")


def confirmar(db: Session) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=422, detail="Ese programa ya tiene una convocatoria")


def reemplazar_programas(db: Session, fila: Convocatoria, claves: list[str]) -> None:
    actuales = {anexo.programa for anexo in fila.anexos if anexo.programa}
    quitados = actuales - set(claves)
    if quitados:
        raise HTTPException(status_code=422, detail="Hay un anexo del programa que quieres quitar")
    for item in list(fila.programas):
        db.delete(item)
    db.flush()
    for clave in claves:
        db.add(ConvocatoriaPrograma(convocatoria_id=fila.id, programa=clave))


def reemplazar_documentos(db: Session, fila: Convocatoria, nombres: list[str]) -> None:
    for documento in list(fila.documentos):
        db.delete(documento)
    db.flush()
    vistos: list[str] = []
    for nombre in nombres:
        limpio = nombre.strip()
        if limpio and limpio not in vistos:
            vistos.append(limpio)
            db.add(DocumentoPedido(convocatoria_id=fila.id, nombre=limpio))


def exigir_visible(fila: Convocatoria | None, quien: dict) -> Convocatoria:
    if fila is None or not visible(fila, quien):
        raise HTTPException(status_code=404, detail="La convocatoria no existe")
    return fila


def exigir_borrador(fila: Convocatoria) -> None:
    if fila.estado != "borrador":
        raise HTTPException(status_code=409, detail="Una convocatoria publicada ya no se edita")


@router.get("/programas")
def programas():
    return [{"clave": p.clave, "nombre": p.nombre} for p in CATALOGO.values()]


@router.get("/convocatorias")
def listar(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    filas = db.scalars(
        select(Convocatoria)
        .options(
            selectinload(Convocatoria.programas),
            selectinload(Convocatoria.documentos),
            selectinload(Convocatoria.anexos),
        )
        .order_by(Convocatoria.id.desc())
    ).all()
    return [serializar(fila, quien["fecha_operacion"]) for fila in filas if visible(fila, quien)]


@router.post("/convocatorias")
def crear(cuerpo: ConvocatoriaEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"convocatorias"})
    titulo = cuerpo.titulo.strip()
    if not titulo:
        raise HTTPException(status_code=422, detail="La convocatoria necesita un título")
    validar_fechas(cuerpo.vigencia_inicio, cuerpo.vigencia_fin)
    validar_tipo("individual", cuerpo.programas, publicar=False)
    claves = validar_programas(cuerpo.programas)
    exigir_programa_libre(db, claves)
    fila = Convocatoria(
        titulo=titulo,
        texto=cuerpo.texto.strip(),
        tipo="individual",
        vigencia_inicio=cuerpo.vigencia_inicio,
        vigencia_fin=cuerpo.vigencia_fin,
    )
    db.add(fila)
    db.flush()
    reemplazar_programas(db, fila, claves)
    reemplazar_documentos(db, fila, cuerpo.documentos)
    marcar(fila, quien, alta=True)
    confirmar(db)
    return serializar(carga(db, fila.id), quien["fecha_operacion"])


@router.get("/convocatorias/{convocatoria_id}")
def detalle(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return serializar(exigir_visible(carga(db, convocatoria_id), quien), quien["fecha_operacion"])


@router.patch("/convocatorias/{convocatoria_id}")
def cambiar(
    convocatoria_id: int,
    cuerpo: ConvocatoriaCambio,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"convocatorias"})
    fila = exigir_visible(carga(db, convocatoria_id), quien)
    exigir_borrador(fila)
    if cuerpo.titulo is not None:
        titulo = cuerpo.titulo.strip()
        if not titulo:
            raise HTTPException(status_code=422, detail="La convocatoria necesita un título")
        fila.titulo = titulo
    if cuerpo.texto is not None:
        fila.texto = cuerpo.texto.strip()
    inicio = cuerpo.vigencia_inicio or fila.vigencia_inicio
    fin = cuerpo.vigencia_fin or fila.vigencia_fin
    validar_fechas(inicio, fin)
    fila.vigencia_inicio = inicio
    fila.vigencia_fin = fin
    fila.tipo = "individual"
    if cuerpo.programas is not None:
        claves = validar_programas(cuerpo.programas)
        exigir_programa_libre(db, claves, excepto=fila.id)
        reemplazar_programas(db, fila, claves)
    validar_tipo(fila.tipo, [item.programa for item in fila.programas], publicar=False)
    if cuerpo.documentos is not None:
        reemplazar_documentos(db, fila, cuerpo.documentos)
    marcar(fila, quien)
    confirmar(db)
    return serializar(carga(db, fila.id), quien["fecha_operacion"])


@router.post("/convocatorias/{convocatoria_id}/publicar")
def publicar(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"convocatorias"})
    fila = exigir_visible(carga(db, convocatoria_id), quien)
    exigir_borrador(fila)
    validar_publicacion(
        fila.titulo, fila.vigencia_inicio, fila.vigencia_fin, [item.programa for item in fila.programas],
        bool(fila.ruta_pdf), fila.texto,
    )
    fila.tipo = "individual"
    fila.estado = "publicada"
    marcar(fila, quien)
    db.commit()
    return serializar(carga(db, fila.id), quien["fecha_operacion"])


@router.delete("/convocatorias/{convocatoria_id}")
def eliminar(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"convocatorias"})
    fila = exigir_visible(carga(db, convocatoria_id), quien)
    if fila.estado != "borrador":
        raise HTTPException(status_code=409, detail="Una convocatoria publicada se conserva")
    borrar_carpeta(fila.id)
    db.delete(fila)
    db.commit()
    return {"eliminada": convocatoria_id}


@router.post("/convocatorias/{convocatoria_id}/pdf")
def subir_pdf(
    convocatoria_id: int,
    pdf: UploadFile = File(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"convocatorias"})
    fila = exigir_visible(carga(db, convocatoria_id), quien)
    exigir_borrador(fila)
    firma = pdf.file.read(5)
    pdf.file.seek(0)
    if Path(pdf.filename or "").suffix.lower() != ".pdf" or firma != b"%PDF-":
        raise HTTPException(status_code=422, detail="La convocatoria necesita un PDF válido")
    fila.ruta_pdf = guardar(fila.id, pdf, "convocatoria")
    marcar(fila, quien)
    db.commit()
    return serializar(carga(db, fila.id), quien["fecha_operacion"])


@router.post("/convocatorias/{convocatoria_id}/reglas")
def subir_reglas(
    convocatoria_id: int,
    reglas: UploadFile = File(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"convocatorias"})
    fila = exigir_visible(carga(db, convocatoria_id), quien)
    exigir_borrador(fila)
    fila.ruta_reglas = guardar(fila.id, reglas, "reglas")
    marcar(fila, quien)
    db.commit()
    return serializar(carga(db, fila.id), quien["fecha_operacion"])


@router.get("/convocatorias/{convocatoria_id}/reglas")
def bajar_reglas(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    fila = exigir_visible(carga(db, convocatoria_id), quien)
    if not fila.ruta_reglas:
        raise HTTPException(status_code=404, detail="Esta convocatoria no tiene el documento de reglas de negocio")
    return FileResponse(ruta_absoluta(fila.id, fila.ruta_reglas), filename=f"reglas-de-negocio{Path(fila.ruta_reglas).suffix}")


@router.get("/convocatorias/{convocatoria_id}/pdf")
def bajar_pdf(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    fila = exigir_visible(carga(db, convocatoria_id), quien)
    if not fila.ruta_pdf:
        raise HTTPException(status_code=404, detail="Esta convocatoria no tiene PDF")
    return FileResponse(ruta_absoluta(fila.id, fila.ruta_pdf), filename="convocatoria.pdf")


@router.post("/convocatorias/{convocatoria_id}/resultado")
def publicar_resultado(
    convocatoria_id: int,
    archivo: UploadFile = File(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"comite"})
    fila = carga(db, convocatoria_id)
    if fila is None:
        raise HTTPException(status_code=404, detail="La convocatoria no existe")
    if fila.estado != "publicada":
        raise HTTPException(status_code=409, detail="La convocatoria todavía no está publicada")
    if not (archivo.filename or "").lower().endswith(".pdf"):
        raise HTTPException(status_code=422, detail="La lista tiene que ser un PDF")
    previos = []
    for anexo in list(fila.anexos):
        if anexo.tipo != "resultado" or anexo.origen != "comite" or anexo.programa:
            continue
        try:
            previos.append(ruta_absoluta(fila.id, anexo.ruta))
        except HTTPException:
            pass
        db.delete(anexo)
    db.flush()
    db.add(Anexo(convocatoria_id=fila.id, nombre="Resultados del comité", tipo="resultado", origen="comite", ruta=guardar(fila.id, archivo, "resultado")))
    marcar(fila, quien)
    db.commit()
    for ruta in previos:
        ruta.unlink(missing_ok=True)
    return serializar(carga(db, fila.id), quien["fecha_operacion"])


@router.post("/convocatorias/{convocatoria_id}/listas")
def guardar_listas_publicadas(
    convocatoria_id: int,
    cuerpo: ListasPublicadasEntrada,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"comite"})
    fila = carga(db, convocatoria_id)
    if fila is None:
        raise HTTPException(status_code=404, detail="La convocatoria no existe")
    if fila.estado != "publicada":
        raise HTTPException(status_code=409, detail="La convocatoria todavía no está publicada")
    programa = cuerpo.programa.strip().upper()
    if programa not in {item.programa for item in fila.programas}:
        raise HTTPException(status_code=422, detail="Ese programa no está en la convocatoria")
    try:
        contenido = base64.b64decode(cuerpo.pdf_base64)
    except Exception as exc:
        raise HTTPException(status_code=422, detail="La lista no trae un PDF") from exc
    if not contenido.startswith(b"%PDF-"):
        raise HTTPException(status_code=422, detail="La lista tiene que ser un PDF")
    ficha = programa_de(programa)
    nombre = cuerpo.nombre_programa.strip() or ficha.nombre
    anexo = Anexo(
        convocatoria_id=fila.id,
        nombre=f"Listas de {nombre}",
        tipo="resultado",
        origen="comite",
        programa=programa,
        ruta=guardar_bytes(fila.id, contenido, "listas", ".pdf"),
    )
    db.add(anexo)
    db.flush()
    guardadas = leer_listas(fila.id)
    anterior = guardadas.get(programa) if isinstance(guardadas.get(programa), dict) else {}
    historia = historico(anterior)
    guardadas[programa] = {
        "programa": programa,
        "nombre_programa": nombre,
        "vigente": {
            "tipo": cuerpo.tipo or "primera",
            "sesion": cuerpo.sesion,
            "acuerdo": cuerpo.acuerdo,
            "fecha": cuerpo.fecha,
            "pdf_id": anexo.id,
            "beneficiarios": cuerpo.beneficiarios,
            "espera": cuerpo.espera,
            "no_factibles": cuerpo.no_factibles,
        },
        "anteriores": historia,
    }
    guardar_listas(fila.id, guardadas)
    marcar(fila, quien)
    db.commit()
    return serializar(carga(db, fila.id), quien["fecha_operacion"])


@router.post("/convocatorias/{convocatoria_id}/anexos")
def subir_anexo(
    convocatoria_id: int,
    nombre: str = Form(...),
    tipo: str = Form(...),
    programa: str = Form(""),
    archivo: UploadFile = File(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"convocatorias"})
    fila = exigir_visible(carga(db, convocatoria_id), quien)
    exigir_borrador(fila)
    limpio, clave = validar_anexo(nombre, tipo, programa, {item.programa for item in fila.programas})
    anexo = Anexo(
        convocatoria_id=fila.id,
        nombre=limpio,
        tipo=tipo,
        programa=clave,
        ruta=guardar(fila.id, archivo, "anexo"),
    )
    db.add(anexo)
    marcar(fila, quien)
    db.commit()
    return serializar(carga(db, fila.id), quien["fecha_operacion"])


@router.delete("/convocatorias/{convocatoria_id}/anexos/{anexo_id}")
def quitar_anexo(
    convocatoria_id: int,
    anexo_id: int,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"convocatorias"})
    fila = exigir_visible(carga(db, convocatoria_id), quien)
    exigir_borrador(fila)
    anexo = next((item for item in fila.anexos if item.id == anexo_id), None)
    if anexo is None:
        raise HTTPException(status_code=404, detail="El anexo no existe")
    try:
        ruta = ruta_absoluta(fila.id, anexo.ruta)
    except HTTPException:
        ruta = None
    db.delete(anexo)
    marcar(fila, quien)
    db.commit()
    if ruta is not None:
        ruta.unlink(missing_ok=True)
    return serializar(carga(db, fila.id), quien["fecha_operacion"])


@router.get("/convocatorias/{convocatoria_id}/anexos/{anexo_id}/archivo")
def bajar_anexo(
    convocatoria_id: int,
    anexo_id: int,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    fila = exigir_visible(carga(db, convocatoria_id), quien)
    anexo = next((item for item in fila.anexos if item.id == anexo_id), None)
    if anexo is None:
        raise HTTPException(status_code=404, detail="El anexo no existe")
    return FileResponse(ruta_absoluta(fila.id, anexo.ruta), filename=f"anexo{Path(anexo.ruta).suffix}")
