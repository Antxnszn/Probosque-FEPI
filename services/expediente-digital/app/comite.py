from datetime import date

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.acuse import PROGRAMAS as NOMBRES_PROGRAMA
from app.acuse import pdf_de_lineas
from app.actor import actor, exige
from app.db import sesion
from app.geometria import carpeta_solicitud
from app.modelos import DocumentoSolicitud, ResolucionComite, Solicitud
from app.nombres import uniformar_nombres
from app.solicitudes import carga, marcar, puede_ver, serializar

router = APIRouter(prefix="/interno/v1/comite", tags=["comite"])
RESULTADOS = {"aprobada", "lista_espera", "no_aprobada"}
LISTAS = (
    ("aprobada", "Aprobada con asignación de recursos"),
    ("lista_espera", "Aprobada sin asignación de recursos. Lista de espera"),
    ("no_aprobada", "No aprobada"),
)


def resultados_permitidos(juridico: str, tecnico: str) -> set[str]:
    if juridico == "no_procedente":
        return {"no_aprobada"}
    if juridico != "procedente":
        return set()
    if tecnico == "no_factible":
        return {"no_aprobada"}
    return RESULTADOS.copy() if tecnico == "factible" else set()


def datos_resolucion(fila: ResolucionComite | None):
    if fila is None:
        return None
    return {"id": fila.id, "solicitud_id": fila.solicitud_id, "documento_id": fila.documento_id,
            "resultado": fila.resultado, "sesion": fila.sesion, "acuerdo": fila.acuerdo,
            "fecha_resolucion": fila.fecha_resolucion.isoformat(), "motivo": fila.motivo,
            "observaciones": fila.observaciones, "usuario_id": fila.usuario_id,
            "creado_en": fila.creado_en.isoformat()}


def acceso(quien: dict):
    exige(quien, {"comite"})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")


@router.get("/solicitudes")
def bandeja(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso(quien)
    filas = db.scalars(select(Solicitud).order_by(Solicitud.id.desc())).all()
    resoluciones = {r.solicitud_id: r for r in db.scalars(select(ResolucionComite)).all()}
    return [{**serializar(f, quien), "nombre_solicitante": f.nombre_solicitante,
             "resolucion": datos_resolucion(resoluciones.get(f.id)),
             "resultados_permitidos": sorted(resultados_permitidos(f.dictamen_juridico, f.dictamen_tecnico))}
            for f in filas if puede_ver(f, quien)]


@router.get("/solicitudes/{solicitud_id}")
def detalle(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso(quien)
    fila = carga(db, solicitud_id)
    if fila is None or not puede_ver(fila, quien):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    resolucion = db.scalar(select(ResolucionComite).where(ResolucionComite.solicitud_id == solicitud_id))
    return {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante,
            "resolucion": datos_resolucion(resolucion),
            "resultados_permitidos": sorted(resultados_permitidos(fila.dictamen_juridico, fila.dictamen_tecnico))}


@router.get("/convocatorias/{convocatoria_id}/lista")
def lista_pdf(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso(quien)
    filas = [fila for fila in db.scalars(select(Solicitud).where(Solicitud.convocatoria_id == convocatoria_id)).all() if puede_ver(fila, quien)]
    if not filas:
        raise HTTPException(status_code=404, detail="Esta convocatoria no tiene solicitudes en el comité")
    resoluciones = {
        item.solicitud_id: item
        for item in db.scalars(select(ResolucionComite).where(ResolucionComite.solicitud_id.in_([fila.id for fila in filas]))).all()
    }
    resueltas = [fila for fila in filas if fila.id in resoluciones]
    programa = NOMBRES_PROGRAMA.get(filas[0].programa, filas[0].programa)
    lineas: list[tuple[int, str]] = [
        (18, "PROBOSQUE"),
        (14, "Resultados del comité"),
        (12, f"Convocatoria {convocatoria_id}. Programa: {programa}"),
        (12, ""),
    ]
    for clave, titulo in LISTAS:
        lineas.append((13, titulo))
        grupo = [fila for fila in resueltas if resoluciones[fila.id].resultado == clave]
        if clave == "aprobada" and grupo:
            lineas.append((11, "La firma del contrato es en persona, en los diez días"))
            lineas.append((11, "hábiles siguientes a la publicación de esta lista."))
        lineas.append((11, "Sin solicitudes.") if not grupo else (11, ""))
        for fila in grupo:
            texto = " ".join(f"{fila.folio or 'Sin folio'}  {fila.nombre_solicitante}  {fila.nombre_predio or 'Sin predio'}  {fila.municipio}".split())
            lineas.append((11, texto[:90]))
        lineas.append((12, ""))
    contenido = pdf_de_lineas(lineas)
    return Response(content=contenido, media_type="application/pdf", headers={"Content-Disposition": "inline; filename=resultados-comite.pdf"})


@router.post("/solicitudes/{solicitud_id}/resolucion", status_code=201)
def resolver(solicitud_id: int, resultado: str = Form(...), numero_sesion: str = Form(...),
             acuerdo: str = Form(...), fecha_resolucion: date = Form(...), motivo: str = Form(...),
             observaciones: str = Form(""), archivo: UploadFile = File(...),
             db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso(quien)
    fila = db.scalar(select(Solicitud).where(Solicitud.id == solicitud_id).with_for_update())
    if fila is None or not puede_ver(fila, quien):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    if db.scalar(select(ResolucionComite.id).where(ResolucionComite.solicitud_id == solicitud_id)):
        raise HTTPException(status_code=409, detail="La solicitud ya tiene una resolución")
    if resultado not in RESULTADOS:
        raise HTTPException(status_code=422, detail="Resultado inválido")
    if resultado not in resultados_permitidos(fila.dictamen_juridico, fila.dictamen_tecnico):
        raise HTTPException(status_code=409, detail="Los dictámenes no permiten esta resolución")
    if not numero_sesion.strip() or not acuerdo.strip() or not motivo.strip() or len(numero_sesion.strip()) > 120 or len(acuerdo.strip()) > 120:
        raise HTTPException(status_code=422, detail="Completa los campos obligatorios")
    contenido = archivo.file.read(20 * 1024 * 1024 + 1)
    if len(contenido) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="El archivo pasa de 20 MB")
    if not (archivo.filename or "").lower().endswith(".pdf") or not contenido.startswith(b"%PDF-"):
        raise HTTPException(status_code=422, detail="La evidencia debe ser un PDF válido")
    from uuid import uuid4
    nombre = f"{uuid4().hex}.pdf"
    ruta = carpeta_solicitud(solicitud_id) / nombre
    try:
        ruta.write_bytes(contenido)
        doc = DocumentoSolicitud(solicitud_id=solicitud_id, clase="acuerdo_comite", nombre=(archivo.filename or "acuerdo.pdf")[:240], titulo="Acuerdo del Comité", subido_por=quien["id"], ruta=nombre)
        db.add(doc)
        db.flush()
        resolucion = ResolucionComite(solicitud_id=solicitud_id, documento_id=doc.id, resultado=resultado,
                                     sesion=numero_sesion.strip(), acuerdo=acuerdo.strip(), fecha_resolucion=fecha_resolucion,
                                     motivo=motivo.strip(), observaciones=observaciones.strip(), usuario_id=quien["id"])
        db.add(resolucion)
        fila.estado = "resuelta"
        marcar(fila, quien)
        db.flush()
        db.expire(fila, ["documentos"])
        uniformar_nombres(fila)
        respuesta = datos_resolucion(resolucion)
        db.commit()
        return respuesta
    except IntegrityError as exc:
        db.rollback()
        ruta.unlink(missing_ok=True)
        raise HTTPException(status_code=409, detail="La solicitud ya tiene una resolución") from exc
    except Exception:
        db.rollback()
        ruta.unlink(missing_ok=True)
        raise
