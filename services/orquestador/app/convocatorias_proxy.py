from fastapi import APIRouter, Depends, File, Form, UploadFile

from app.modelos import Cuenta
from app.reenvio import empaquetar, reenviar
from app.seguridad import cuenta_actual, cuenta_opcional, exigir

router = APIRouter(prefix="/api/tramite/v1", tags=["convocatorias"])


@router.get("/programas")
async def programas(cuenta: Cuenta | None = Depends(cuenta_opcional)):
    return await reenviar("GET", "/interno/v1/programas", cuenta)


@router.get("/convocatorias")
async def listar(cuenta: Cuenta | None = Depends(cuenta_opcional)):
    return await reenviar("GET", "/interno/v1/convocatorias", cuenta)


@router.post("/convocatorias")
async def crear(cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"convocatorias"})
    return await reenviar("POST", "/interno/v1/convocatorias", cuenta, cuerpo)


@router.get("/convocatorias/{convocatoria_id}")
async def detalle(convocatoria_id: int, cuenta: Cuenta | None = Depends(cuenta_opcional)):
    return await reenviar("GET", f"/interno/v1/convocatorias/{convocatoria_id}", cuenta)


@router.patch("/convocatorias/{convocatoria_id}")
async def cambiar(convocatoria_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"convocatorias"})
    return await reenviar("PATCH", f"/interno/v1/convocatorias/{convocatoria_id}", cuenta, cuerpo)


@router.post("/convocatorias/{convocatoria_id}/publicar")
async def publicar(convocatoria_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"convocatorias"})
    return await reenviar("POST", f"/interno/v1/convocatorias/{convocatoria_id}/publicar", cuenta)


@router.delete("/convocatorias/{convocatoria_id}")
async def eliminar(convocatoria_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"convocatorias"})
    return await reenviar("DELETE", f"/interno/v1/convocatorias/{convocatoria_id}", cuenta)


@router.post("/convocatorias/{convocatoria_id}/pdf")
async def subir_pdf(
    convocatoria_id: int,
    pdf: UploadFile = File(...),
    cuenta: Cuenta = Depends(cuenta_actual),
):
    exigir(cuenta, {"convocatorias"})
    return await reenviar(
        "POST",
        f"/interno/v1/convocatorias/{convocatoria_id}/pdf",
        cuenta,
        archivos=[await empaquetar(pdf, "pdf")],
    )


@router.post("/convocatorias/{convocatoria_id}/reglas")
async def subir_reglas(
    convocatoria_id: int,
    reglas: UploadFile = File(...),
    cuenta: Cuenta = Depends(cuenta_actual),
):
    exigir(cuenta, {"convocatorias"})
    return await reenviar(
        "POST",
        f"/interno/v1/convocatorias/{convocatoria_id}/reglas",
        cuenta,
        archivos=[await empaquetar(reglas, "reglas")],
    )


@router.get("/convocatorias/{convocatoria_id}/reglas")
async def bajar_reglas(convocatoria_id: int, cuenta: Cuenta | None = Depends(cuenta_opcional)):
    return await reenviar("GET", f"/interno/v1/convocatorias/{convocatoria_id}/reglas", cuenta)


@router.get("/convocatorias/{convocatoria_id}/pdf")
async def bajar_pdf(convocatoria_id: int, cuenta: Cuenta | None = Depends(cuenta_opcional)):
    return await reenviar("GET", f"/interno/v1/convocatorias/{convocatoria_id}/pdf", cuenta)


@router.post("/convocatorias/{convocatoria_id}/anexos")
async def subir_anexo(
    convocatoria_id: int,
    nombre: str = Form(...),
    tipo: str = Form(...),
    programa: str = Form(""),
    archivo: UploadFile = File(...),
    cuenta: Cuenta = Depends(cuenta_actual),
):
    exigir(cuenta, {"convocatorias"})
    campo, carga = await empaquetar(archivo, "archivo")
    return await reenviar(
        "POST",
        f"/interno/v1/convocatorias/{convocatoria_id}/anexos",
        cuenta,
        archivos=[
            ("nombre", (None, nombre)),
            ("tipo", (None, tipo)),
            ("programa", (None, programa)),
            (campo, carga),
        ],
    )


@router.delete("/convocatorias/{convocatoria_id}/anexos/{anexo_id}")
async def quitar_anexo(convocatoria_id: int, anexo_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"convocatorias"})
    return await reenviar("DELETE", f"/interno/v1/convocatorias/{convocatoria_id}/anexos/{anexo_id}", cuenta)


@router.get("/convocatorias/{convocatoria_id}/anexos/{anexo_id}/archivo")
async def bajar_anexo(convocatoria_id: int, anexo_id: int, cuenta: Cuenta | None = Depends(cuenta_opcional)):
    return await reenviar("GET", f"/interno/v1/convocatorias/{convocatoria_id}/anexos/{anexo_id}/archivo", cuenta)
