"""Rutas de formalización, seguimiento y adhesión.

Solo convierten HTTP, comprueban el puesto y delegan los casos de uso.
"""

from fastapi import APIRouter, Depends, File, Form, UploadFile
from sqlalchemy.orm import Session

from app.api.dependencias import acceso_finanzas, acceso_seguimiento, acceso_tecnica, actor, exige
from app.api.rutas.solicitudes import serializar
from app.aplicacion import formalizacion as casos
from app.infraestructura.base_datos import sesion

router = APIRouter(prefix="/interno/v1", tags=["formalizacion"])


@router.get("/finanzas/pagos")
def datos_pago(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_finanzas(quien)
    return casos.datos_pago(db)


@router.get("/finanzas/solicitudes")
def bandeja_finanzas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_finanzas(quien)
    return [
        {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}
        for fila in casos.bandeja_finanzas(db, quien)
    ]


@router.get("/finanzas/solicitudes/{solicitud_id}")
def detalle_finanzas(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_finanzas(quien)
    fila = casos.detalle_finanzas(db, solicitud_id, quien)
    return {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}


@router.post("/finanzas/solicitudes/{solicitud_id}/contrato", status_code=201)
def guardar_contrato(
    solicitud_id: int,
    formalizado: str = Form(...),
    compromisos: list[str] = Form(...),
    clabe: str = Form(""),
    archivo: UploadFile | None = File(None),
    metas: UploadFile | None = File(None),
    cuenta: UploadFile | None = File(None),
    anexo: UploadFile | None = File(None),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    acceso_finanzas(quien)
    fila = casos.guardar_contrato(
        db,
        solicitud_id,
        formalizado=formalizado,
        compromisos=compromisos,
        clabe=clabe,
        archivo=archivo,
        metas=metas,
        cuenta=cuenta,
        anexo=anexo,
        quien=quien,
    )
    return serializar(fila, quien)


@router.get("/seguimiento/solicitudes")
def bandeja_seguimiento(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    return casos.bandeja_seguimiento(db)


@router.get("/seguimiento/solicitudes/{solicitud_id}")
def detalle_seguimiento(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_seguimiento(quien)
    fila = casos.detalle_seguimiento(db, solicitud_id, quien)
    return {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}


@router.post("/seguimiento/compromisos/{compromiso_id}")
def marcar_compromiso(
    compromiso_id: int,
    marcado: str = Form(...),
    archivo: UploadFile | None = File(None),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    acceso_seguimiento(quien)
    return serializar(casos.marcar_compromiso(db, compromiso_id, marcado, archivo, quien), quien)


@router.post("/solicitudes/{solicitud_id}/informe")
def guardar_informe(
    solicitud_id: int,
    clave: str = Form(...),
    archivo: UploadFile | None = File(None),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"solicitante"})
    return serializar(casos.guardar_informe(db, solicitud_id, clave, archivo, quien), quien)


@router.post("/seguimiento/solicitudes/{solicitud_id}/informe")
def marcar_informe(
    solicitud_id: int,
    marca: str = Form(...),
    correccion: str = Form(""),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    acceso_seguimiento(quien)
    fila = casos.marcar_informe(db, solicitud_id, marca, correccion, quien)
    return {**serializar(fila, quien), "nombre_solicitante": fila.nombre_solicitante}


@router.get("/tecnica/adhesion")
def bandeja_adhesion(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_tecnica(quien)
    return casos.bandeja_adhesion(db)


@router.get("/tecnica/adhesion/{solicitud_id}")
def detalle_adhesion(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    acceso_tecnica(quien)
    return casos.detalle_adhesion(db, solicitud_id)


@router.post("/tecnica/adhesion/{solicitud_id}", status_code=201)
def guardar_adhesion(
    solicitud_id: int,
    instrumento: str = Form("adhesion"),
    archivo: UploadFile | None = File(None),
    metas: UploadFile | None = File(None),
    asesor: UploadFile | None = File(None),
    proyecto: UploadFile | None = File(None),
    documento_bancario: UploadFile | None = File(None),
    banco: str = Form(""),
    cuenta: str = Form(""),
    clabe: str = Form(""),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    acceso_tecnica(quien)
    return casos.guardar_adhesion(
        db,
        solicitud_id,
        instrumento_texto=instrumento,
        archivo=archivo,
        metas=metas,
        asesor=asesor,
        proyecto=proyecto,
        documento_bancario=documento_bancario,
        banco=banco,
        cuenta=cuenta,
        clabe=clabe,
        quien=quien,
    )
