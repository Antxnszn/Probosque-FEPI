"""Rutas internas de Convocatorias. Solo convierten HTTP y delegan los casos de uso."""

from fastapi import APIRouter, Depends, File, Form, Header, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from app.api.contratos import ConvocatoriaCambio, ConvocatoriaEntrada, ListasPublicadasEntrada
from app.api.dependencias import actor, exige
from app.api.presentacion import serializar
from app.aplicacion import convocatorias as casos
from app.infraestructura.base_datos import sesion
from app.programas import CATALOGO

router = APIRouter(prefix="/interno/v1", tags=["convocatorias"])


def _archivo(subido: UploadFile) -> casos.Archivo:
    return casos.Archivo(nombre=subido.filename or "", contenido=subido.file.read())


@router.get("/programas")
def programas():
    return [{"clave": p.clave, "nombre": p.nombre} for p in CATALOGO.values()]


@router.get("/convocatorias")
def listar(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return [serializar(fila, quien["fecha_operacion"]) for fila in casos.listar(db, quien)]


@router.post("/convocatorias")
def crear(cuerpo: ConvocatoriaEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"convocatorias"})
    return serializar(casos.crear(db, cuerpo, quien), quien["fecha_operacion"])


@router.get("/convocatorias/{convocatoria_id}")
def detalle(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return serializar(casos.detalle(db, convocatoria_id, quien), quien["fecha_operacion"])


@router.patch("/convocatorias/{convocatoria_id}")
def cambiar(
    convocatoria_id: int,
    cuerpo: ConvocatoriaCambio,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"convocatorias"})
    return serializar(casos.cambiar(db, convocatoria_id, cuerpo, quien), quien["fecha_operacion"])


@router.post("/convocatorias/{convocatoria_id}/publicar")
def publicar(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"convocatorias"})
    return serializar(casos.publicar(db, convocatoria_id, quien), quien["fecha_operacion"])


@router.post("/convocatorias/{convocatoria_id}/cerrar")
def cerrar(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"uippe"})
    return serializar(casos.cerrar(db, convocatoria_id, quien), quien["fecha_operacion"])


@router.delete("/convocatorias/{convocatoria_id}")
def eliminar(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"convocatorias"})
    return {"eliminada": casos.eliminar(db, convocatoria_id, quien)}


@router.post("/convocatorias/{convocatoria_id}/pdf")
def subir_pdf(
    convocatoria_id: int,
    pdf: UploadFile = File(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"convocatorias"})
    return serializar(casos.subir_pdf(db, convocatoria_id, _archivo(pdf), quien), quien["fecha_operacion"])


@router.post("/convocatorias/{convocatoria_id}/reglas")
def subir_reglas(
    convocatoria_id: int,
    reglas: UploadFile = File(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"convocatorias"})
    return serializar(casos.subir_reglas(db, convocatoria_id, _archivo(reglas), quien), quien["fecha_operacion"])


@router.get("/convocatorias/{convocatoria_id}/reglas")
def bajar_reglas(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    ruta, nombre = casos.bajar_reglas(db, convocatoria_id, quien)
    return FileResponse(ruta, filename=nombre)


@router.get("/convocatorias/{convocatoria_id}/pdf")
def bajar_pdf(convocatoria_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    ruta, nombre = casos.bajar_pdf(db, convocatoria_id, quien)
    return FileResponse(ruta, filename=nombre)


@router.post("/convocatorias/{convocatoria_id}/resultado")
def publicar_resultado(
    convocatoria_id: int,
    archivo: UploadFile = File(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"comite"})
    return serializar(
        casos.publicar_resultado(db, convocatoria_id, _archivo(archivo), quien), quien["fecha_operacion"]
    )


@router.post("/convocatorias/{convocatoria_id}/listas")
def guardar_listas_publicadas(
    convocatoria_id: int,
    cuerpo: ListasPublicadasEntrada,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
    operacion_id: str = Header("", alias="X-Operacion-ID"),
):
    exige(quien, {"comite"})
    return serializar(
        casos.guardar_listas_publicadas(db, convocatoria_id, cuerpo, quien, operacion_id),
        quien["fecha_operacion"],
    )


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
    return serializar(
        casos.subir_anexo(db, convocatoria_id, nombre, tipo, programa, _archivo(archivo), quien),
        quien["fecha_operacion"],
    )


@router.delete("/convocatorias/{convocatoria_id}/anexos/{anexo_id}")
def quitar_anexo(
    convocatoria_id: int,
    anexo_id: int,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"convocatorias"})
    return serializar(casos.quitar_anexo(db, convocatoria_id, anexo_id, quien), quien["fecha_operacion"])


@router.get("/convocatorias/{convocatoria_id}/anexos/{anexo_id}/archivo")
def bajar_anexo(
    convocatoria_id: int,
    anexo_id: int,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    ruta, nombre = casos.bajar_anexo(db, convocatoria_id, anexo_id, quien)
    return FileResponse(ruta, filename=nombre)
