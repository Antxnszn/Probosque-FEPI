"""Rutas del Comité: acuse, bandeja, listas y resolución.

Solo convierten HTTP y delegan los casos de uso.
"""

from datetime import date

from fastapi import APIRouter, Depends, File, Form, Header, HTTPException, UploadFile
from fastapi.responses import Response
from sqlalchemy.orm import Session

from app.api.dependencias import acceso_comite, actor, servicio
from app.api.rutas.solicitudes import serializar
from app.aplicacion import comite as casos
from app.contratos.comite import AcuseEntrada, MaterializarAcuse, PublicarListasEntrada
from app.infraestructura.base_datos import sesion
from app.infraestructura.documentos.comite import guardar_acuse_sesion
from app.infraestructura.modelos import ResolucionComite

router = APIRouter(prefix="/interno/v1/comite", tags=["comite"])


def datos_resolucion(fila: ResolucionComite | None):
    if fila is None:
        return None
    return {
        "id": fila.id,
        "solicitud_id": fila.solicitud_id,
        "documento_id": fila.documento_id,
        "resultado": fila.resultado,
        "sesion": fila.sesion,
        "acuerdo": fila.acuerdo,
        "fecha_resolucion": fila.fecha_resolucion.isoformat(),
        "motivo": fila.motivo,
        "observaciones": fila.observaciones,
        "usuario_id": fila.usuario_id,
        "creado_en": fila.creado_en.isoformat(),
    }


@router.post("/acuse")
def acuse_sesion(cuerpo: AcuseEntrada, quien: dict = Depends(actor)):
    acceso_comite(quien)
    raise HTTPException(
        status_code=410,
        detail="El acta de sesión se registra en Dictaminación; el escritor anterior está deshabilitado",
    )


@router.post("/acuse/materializar")
def materializar_acuse(cuerpo: MaterializarAcuse, quien: dict = Depends(actor)):
    servicio(quien, {"orquestador"})
    contenido = casos.pdf_acuse_confirmado(cuerpo.cuerpo, cuerpo.evaluacion)
    nombre = guardar_acuse_sesion(contenido, cuerpo.cuerpo.programa)
    return Response(
        content=contenido,
        media_type="application/pdf",
        headers={"Content-Disposition": f'inline; filename="{nombre}"'},
    )


@router.get("/solicitudes")
def bandeja(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_comite(quien)
    return [
        {
            **serializar(fila, quien),
            "nombre_solicitante": fila.nombre_solicitante,
            "resolucion": datos_resolucion(resolucion),
            "resultados_permitidos": permitidos,
        }
        for fila, resolucion, permitidos in casos.bandeja(db, quien)
    ]


@router.get("/solicitudes/{solicitud_id}")
def detalle(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_comite(quien)
    fila, resolucion, permitidos = casos.detalle(db, solicitud_id, quien)
    return {
        **serializar(fila, quien),
        "nombre_solicitante": fila.nombre_solicitante,
        "resolucion": datos_resolucion(resolucion),
        "resultados_permitidos": permitidos,
    }


@router.get("/convocatorias/{convocatoria_id}/lista")
def lista_pdf(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_comite(quien)
    filas, resoluciones = casos.lista_para_pdf(db, convocatoria_id, quien)
    contenido = casos.pdf_lista(convocatoria_id, filas, resoluciones)
    return Response(
        content=contenido,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline; filename=resultados-comite.pdf"},
    )


@router.get("/resoluciones/exportar")
def exportar_resoluciones(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    servicio(quien, {"orquestador"})
    return casos.exportar_resoluciones(db)


@router.post("/convocatorias/{convocatoria_id}/publicar-listas")
def publicar_listas(
    convocatoria_id: int,
    cuerpo: PublicarListasEntrada,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
    operacion_id: str = Header("", alias="X-Operacion-ID"),
):
    acceso_comite(quien)
    return casos.publicar_listas(db, convocatoria_id, cuerpo, quien, operacion_id)


@router.post("/solicitudes/{solicitud_id}/resolucion", status_code=201)
def resolver(
    solicitud_id: int,
    resultado: str = Form(...),
    numero_sesion: str = Form(...),
    acuerdo: str = Form(...),
    fecha_resolucion: date = Form(...),
    motivo: str = Form(...),
    observaciones: str = Form(""),
    archivo: UploadFile = File(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
    operacion_id: str = Header("", alias="X-Operacion-ID"),
):
    acceso_comite(quien)
    resolucion = casos.resolver(
        db,
        solicitud_id,
        resultado=resultado,
        numero_sesion=numero_sesion,
        acuerdo=acuerdo,
        fecha_resolucion=fecha_resolucion,
        motivo=motivo,
        observaciones=observaciones,
        archivo=archivo,
        quien=quien,
        operacion_id=operacion_id,
    )
    return datos_resolucion(resolucion)
