import hashlib
import json

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response

from app.publicaciones import publicar_con_recuperacion
from app.reenvio import Servicio, datos_json, empaquetar, pedir, reenviar
from app.modelos import Cuenta
from app.seguridad import cuenta_actual, exigir

router = APIRouter(prefix="/api/tramite/v1", tags=["solicitudes"])


def _solicitante(cuenta: Cuenta) -> None:
    if cuenta.clase != "solicitante":
        raise HTTPException(status_code=403, detail="Solo quien solicita puede modificar su solicitud")


async def obtener_convocatoria(convocatoria_id: int, cuenta: Cuenta, ausencia: str) -> dict:
    try:
        respuesta = await Servicio.CONVOCATORIAS.solicitar(
            "GET", f"/interno/v1/convocatorias/{convocatoria_id}", cuenta, espera=30,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Convocatorias no responde") from exc
    if respuesta.status_code != 200:
        raise HTTPException(status_code=404, detail=ausencia)
    fila = datos_json(respuesta)
    if not isinstance(fila, dict) or "lectura" not in fila:
        raise HTTPException(502, "Convocatorias no devolvió la lectura de vigencia")
    return fila


async def convocatoria_abierta(convocatoria_id: int, programa: str, cuenta: Cuenta) -> list[str]:
    fila = await obtener_convocatoria(convocatoria_id, cuenta, "La convocatoria no está publicada")
    if fila.get("estado") != "publicada" or fila.get("lectura") != "Recepción abierta":
        raise HTTPException(status_code=422, detail="La recepción de esta convocatoria no está abierta")
    claves = {item["clave"] for item in fila.get("programas", [])}
    if programa not in claves:
        raise HTTPException(status_code=422, detail="Ese programa no está en la convocatoria")
    return list(fila.get("documentos") or [])


@router.get("/solicitudes")
async def listar(cuenta: Cuenta = Depends(cuenta_actual)):
    return await pedir("GET", "/interno/v1/solicitudes", cuenta)


@router.post("/solicitudes")
async def crear(cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    _solicitante(cuenta)
    await convocatoria_abierta(int(cuerpo.get("convocatoria_id") or 0), str(cuerpo.get("programa") or ""), cuenta)
    return await pedir("POST", "/interno/v1/solicitudes", cuenta, cuerpo)


@router.post("/solicitudes/requisitos-documentales")
async def requisitos_documentales(cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    _solicitante(cuenta)
    solicitud = cuerpo.get("solicitud") or {}
    documentos = await convocatoria_abierta(int(solicitud.get("convocatoria_id") or 0), str(solicitud.get("programa") or ""), cuenta)
    return await pedir("POST", "/interno/v1/solicitudes/requisitos-documentales", cuenta,
                       {"solicitud_id": cuerpo.get("solicitud_id"), "solicitud": solicitud, "documentos": documentos})


@router.get("/solicitudes/{solicitud_id}")
async def detalle(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    return await pedir("GET", f"/interno/v1/solicitudes/{solicitud_id}", cuenta)


@router.put("/solicitudes/{solicitud_id}/validacion-superficie")
async def validar_superficie(solicitud_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    return await pedir("PUT", f"/interno/v1/solicitudes/{solicitud_id}/validacion-superficie", cuenta, cuerpo)


@router.put('/solicitudes/{solicitud_id}/visita')
async def programar_visita(solicitud_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {'area_tecnica'})
    datos = {**cuerpo, 'responsable_nombre': cuenta.nombre}
    return await pedir('PUT', f'/interno/v1/solicitudes/{solicitud_id}/visita', cuenta, datos)


@router.post("/solicitudes/{solicitud_id}/parametros")
async def parametros_visita(solicitud_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    return await pedir("POST", f"/interno/v1/solicitudes/{solicitud_id}/parametros", cuenta, cuerpo)


@router.get('/solicitudes/{solicitud_id}/informe-visita')
async def consultar_informe_visita(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {'delegacion', 'area_tecnica', 'coordinacion_delegaciones', 'unidad_juridica', 'comite', 'super_admin'})
    return await pedir('GET', f'/interno/v1/solicitudes/{solicitud_id}/informe-visita', cuenta)


@router.put('/solicitudes/{solicitud_id}/informe-visita')
async def guardar_informe_visita(solicitud_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {'delegacion'})
    return await pedir('PUT', f'/interno/v1/solicitudes/{solicitud_id}/informe-visita', cuenta, {**cuerpo, 'responsable_nombre': cuenta.nombre})


@router.post('/solicitudes/{solicitud_id}/informe-visita/documentos')
async def documento_informe_visita(solicitud_id: int, tipo: str = Form(...), archivo: UploadFile = File(...), cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {'delegacion'})
    campo, carga = await empaquetar(archivo, 'archivo')
    return await pedir('POST', f'/interno/v1/solicitudes/{solicitud_id}/informe-visita/documentos', cuenta, archivos=[(campo, carga), ('tipo', (None, tipo))])


@router.post('/solicitudes/{solicitud_id}/informe-visita/shapefile')
async def shapefile_visita(
    solicitud_id: int,
    shp: UploadFile = File(...),
    shx: UploadFile = File(...),
    dbf: UploadFile = File(...),
    cuenta: Cuenta = Depends(cuenta_actual),
):
    exigir(cuenta, {'delegacion'})
    return await pedir(
        'POST',
        f'/interno/v1/solicitudes/{solicitud_id}/informe-visita/shapefile',
        cuenta,
        archivos=[await empaquetar(shp, 'shp'), await empaquetar(shx, 'shx'), await empaquetar(dbf, 'dbf')],
    )


@router.post('/solicitudes/{solicitud_id}/informe-visita/poligono')
async def poligono_visita(solicitud_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {'delegacion'})
    return await pedir('POST', f'/interno/v1/solicitudes/{solicitud_id}/informe-visita/poligono', cuenta, cuerpo)


@router.post("/solicitudes/{solicitud_id}/validacion-superficie/calcular")
async def calcular_superficie(solicitud_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    return await pedir("POST", f"/interno/v1/solicitudes/{solicitud_id}/validacion-superficie/calcular", cuenta, cuerpo)


@router.post("/solicitudes/{solicitud_id}/validacion-superficie/evidencia")
async def evidencia_visita(solicitud_id: int, archivo: UploadFile = File(...), cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    campo, carga = await empaquetar(archivo, "archivo")
    return await pedir("POST", f"/interno/v1/solicitudes/{solicitud_id}/validacion-superficie/evidencia", cuenta, archivos=[(campo, carga)])


@router.get("/listas/propuesta")
async def propuesta_listas(convocatoria_id: int | None = None, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica", "comite"})
    filtro = f"?convocatoria_id={convocatoria_id}" if convocatoria_id is not None else ""
    return await pedir("GET", "/interno/v1/listas/propuesta" + filtro, cuenta)


@router.get("/listas/solicitudes")
async def listar_listas(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica", "comite"})
    return await pedir("GET", "/interno/v1/listas/solicitudes", cuenta)


@router.put("/listas/solicitudes/{solicitud_id}/superficie")
async def asignar_superficie(solicitud_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica", "comite"})
    return await pedir("PUT", f"/interno/v1/listas/solicitudes/{solicitud_id}/superficie", cuenta, cuerpo)


@router.get("/comite/solicitudes")
async def bandeja_comite(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"comite"})
    return await pedir("GET", "/interno/v1/comite/solicitudes", cuenta)


@router.get("/comite/solicitudes/{solicitud_id}")
async def detalle_comite(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"comite"})
    return await pedir("GET", f"/interno/v1/comite/solicitudes/{solicitud_id}", cuenta)


@router.post("/comite/solicitudes/{solicitud_id}/resolucion")
async def resolver_comite(solicitud_id: int, resultado: str = Form(...), numero_sesion: str = Form(...),
                         acuerdo: str = Form(...), fecha_resolucion: str = Form(...), motivo: str = Form(...),
                         observaciones: str = Form(""), archivo: UploadFile = File(...),
                         cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"comite"})
    campo, carga = await empaquetar(archivo, "archivo")
    campos = {"resultado": resultado, "numero_sesion": numero_sesion, "acuerdo": acuerdo,
              "fecha_resolucion": fecha_resolucion, "motivo": motivo, "observaciones": observaciones}
    archivos = [(clave, (None, valor)) for clave, valor in campos.items()]
    archivos.append((campo, carga))
    return await pedir("POST", f"/interno/v1/comite/solicitudes/{solicitud_id}/resolucion", cuenta, archivos=archivos)


@router.post("/comite/acuse")
async def acuse_comite(cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    """El acta se decide y persiste en Dictaminación; Expediente materializa el PDF."""
    exigir(cuenta, {"comite"})
    try:
        acto = await Servicio.DICTAMINACION.solicitar(
            "POST", "/interno/v1/sesiones-comite", cuenta, cuerpo
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Dictaminación no responde") from exc
    if acto.status_code != 200:
        return _error_interno(acto)
    acta = datos_json(acto)
    try:
        documento = await Servicio.EXPEDIENTE.solicitar(
            "POST",
            "/interno/v1/comite/acuse/materializar",
            cuenta,
            {"cuerpo": cuerpo, "evaluacion": acta["evaluacion"]},
            servicio=True,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="El acta quedó registrada; reintente para materializarla") from exc
    if documento.status_code != 200:
        raise HTTPException(status_code=503, detail="El acta quedó registrada; reintente para materializarla")
    return Response(
        content=documento.content,
        media_type=documento.headers.get("content-type", "application/pdf"),
        headers={"content-disposition": documento.headers.get("content-disposition", 'inline; filename="acuse.pdf"')},
    )


@router.get("/comite/convocatorias/{convocatoria_id}/lista")
async def lista_comite(convocatoria_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"comite"})
    return await pedir("GET", f"/interno/v1/comite/convocatorias/{convocatoria_id}/lista", cuenta)


@router.post("/comite/convocatorias/{convocatoria_id}/listas")
async def publicar_listas_convocatoria(convocatoria_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"comite"})
    programa = str((cuerpo or {}).get("programa") or "").strip().upper()
    try:
        consulta = await Servicio.CONVOCATORIAS.solicitar(
            "GET", f"/interno/v1/convocatorias/{convocatoria_id}", cuenta,
        )
    except httpx.HTTPError:
        return JSONResponse(status_code=503, content={"detail": "Convocatorias no responde"})
    if consulta.status_code != 200:
        detalle = "La convocatoria no existe"
        if "application/json" in consulta.headers.get("content-type", ""):
            detalle = datos_json(consulta).get("detail") or detalle
        return JSONResponse(status_code=consulta.status_code, content={"detail": detalle})
    fila = datos_json(consulta)
    if fila.get("estado") != "publicada":
        return JSONResponse(status_code=409, content={"detail": "La convocatoria todavía no está publicada"})
    claves = {item.get("clave") for item in fila.get("programas") or []}
    if programa not in claves:
        return JSONResponse(status_code=422, content={"detail": "Ese programa no está en la convocatoria"})
    return await publicar_con_recuperacion(convocatoria_id, cuerpo, cuenta, programa)


@router.post("/comite/convocatorias/{convocatoria_id}/publicar")
async def publicar_lista(convocatoria_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"comite"})
    pdf = await pedir("GET", f"/interno/v1/comite/convocatorias/{convocatoria_id}/lista", cuenta)
    if pdf.status_code != 200:
        return pdf
    return await reenviar(
        "POST",
        f"/interno/v1/convocatorias/{convocatoria_id}/resultado",
        cuenta,
        archivos=[("archivo", ("resultados.pdf", pdf.body, "application/pdf"))],
    )


@router.get("/finanzas/presupuesto")
async def consultar_presupuesto(programa: str = "CC", cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas", "comite", "area_tecnica"})
    return await pedir("GET", f"/interno/v1/finanzas/presupuesto?programa={programa}", cuenta)


@router.post("/finanzas/presupuesto", status_code=201)
async def registrar_presupuesto(cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas"})
    return await pedir("POST", "/interno/v1/finanzas/presupuesto", cuenta, cuerpo)


@router.get("/tecnica/adhesion")
async def bandeja_adhesion(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica"})
    return await pedir("GET", "/interno/v1/tecnica/adhesion", cuenta)


@router.get("/tecnica/adhesion/{solicitud_id}")
async def detalle_adhesion(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica"})
    return await pedir("GET", f"/interno/v1/tecnica/adhesion/{solicitud_id}", cuenta)


@router.post("/tecnica/adhesion/{solicitud_id}", status_code=201)
async def guardar_adhesion(solicitud_id: int, instrumento: str = Form("adhesion"), archivo: UploadFile | None = File(None),
                           metas: UploadFile | None = File(None), asesor: UploadFile | None = File(None),
                           proyecto: UploadFile | None = File(None),
                           documento_bancario: UploadFile | None = File(None), banco: str = Form(""),
                           cuenta_bancaria: str = Form("", alias="cuenta"), clabe: str = Form(""),
                           cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica"})
    archivos = [("instrumento", (None, instrumento)), ("banco", (None, banco)), ("cuenta", (None, cuenta_bancaria)), ("clabe", (None, clabe))]
    for carga, campo in ((archivo, "archivo"), (metas, "metas"), (asesor, "asesor"), (proyecto, "proyecto"), (documento_bancario, "documento_bancario")):
        if carga is not None and carga.filename:
            nombre, empaque = await empaquetar(carga, campo)
            archivos.append((nombre, empaque))
    return await pedir("POST", f"/interno/v1/tecnica/adhesion/{solicitud_id}", cuenta, archivos=archivos)


@router.get("/finanzas/pagos")
async def datos_pago(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas"})
    return await pedir("GET", "/interno/v1/finanzas/pagos", cuenta)


@router.get("/finanzas/solicitudes")
async def bandeja_finanzas(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas"})
    return await pedir("GET", "/interno/v1/finanzas/solicitudes", cuenta)


@router.get("/finanzas/solicitudes/{solicitud_id}")
async def detalle_finanzas(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas"})
    return await pedir("GET", f"/interno/v1/finanzas/solicitudes/{solicitud_id}", cuenta)


@router.post("/finanzas/solicitudes/{solicitud_id}/contrato")
async def guardar_contrato(solicitud_id: int, formalizado: str = Form(...), compromisos: list[str] = Form(...),
                           clabe: str = Form(""), archivo: UploadFile | None = File(None),
                           metas: UploadFile | None = File(None), cuenta_archivo: UploadFile | None = File(None, alias="cuenta"),
                           anexo: UploadFile | None = File(None), cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas"})
    archivos = [("formalizado", (None, formalizado)), ("clabe", (None, clabe))]
    archivos += [("compromisos", (None, texto)) for texto in compromisos]
    for carga, campo in ((archivo, "archivo"), (metas, "metas"), (cuenta_archivo, "cuenta"), (anexo, "anexo")):
        if carga is not None and carga.filename:
            nombre, empaque = await empaquetar(carga, campo)
            archivos.append((nombre, empaque))
    return await pedir("POST", f"/interno/v1/finanzas/solicitudes/{solicitud_id}/contrato", cuenta, archivos=archivos)


@router.get("/seguimiento/solicitudes")
async def bandeja_seguimiento(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"seguimiento"})
    return await pedir("GET", "/interno/v1/seguimiento/solicitudes", cuenta)


@router.get("/seguimiento/solicitudes/{solicitud_id}")
async def detalle_seguimiento(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"seguimiento"})
    return await pedir("GET", f"/interno/v1/seguimiento/solicitudes/{solicitud_id}", cuenta)


@router.post("/seguimiento/compromisos/{compromiso_id}")
async def marcar_compromiso(compromiso_id: int, marcado: str = Form(...), archivo: UploadFile | None = File(None),
                            cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"seguimiento"})
    archivos = [("marcado", (None, marcado))]
    if archivo is not None and archivo.filename:
        campo, carga = await empaquetar(archivo, "archivo")
        archivos.append((campo, carga))
    return await pedir("POST", f"/interno/v1/seguimiento/compromisos/{compromiso_id}", cuenta, archivos=archivos)


@router.get("/delegacion/seguimiento")
async def bandeja_periodo(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    return await pedir("GET", "/interno/v1/delegacion/seguimiento", cuenta)


@router.get("/delegacion/seguimiento/{solicitud_id}")
async def detalle_periodo(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    return await pedir("GET", f"/interno/v1/delegacion/seguimiento/{solicitud_id}", cuenta)


@router.post("/delegacion/seguimiento/{solicitud_id}/visitas", status_code=201)
async def guardar_visita(solicitud_id: int, fecha: str = Form(...), archivo: UploadFile | None = File(None),
                         medicion: str = Form(""), cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    archivos = [("fecha", (None, fecha))]
    if medicion:
        archivos.append(("medicion", (None, medicion)))
    if archivo is not None and archivo.filename:
        campo, carga = await empaquetar(archivo, "archivo")
        archivos.append((campo, carga))
    return await pedir("POST", f"/interno/v1/delegacion/seguimiento/{solicitud_id}/visitas", cuenta, archivos=archivos)


@router.post("/delegacion/seguimiento/{solicitud_id}/visitas/{visita_id}")
async def marcar_visita(solicitud_id: int, visita_id: int, cierre: str = Form(""), resultado: str = Form(""),
                        causa: str = Form(""), superficie: str = Form(""), cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    archivos = []
    if cierre:
        archivos.append(("cierre", (None, cierre)))
    if resultado:
        archivos.append(("resultado", (None, resultado)))
        archivos.append(("causa", (None, causa)))
        archivos.append(("superficie", (None, superficie)))
    return await pedir(
        "POST",
        f"/interno/v1/delegacion/seguimiento/{solicitud_id}/visitas/{visita_id}",
        cuenta,
        archivos=archivos,
    )


@router.post("/delegacion/seguimiento/{solicitud_id}/archivo")
async def guardar_formato(solicitud_id: int, clave: str = Form(...), archivo: UploadFile | None = File(None),
                          cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    archivos = [("clave", (None, clave))]
    if archivo is not None and archivo.filename:
        campo, carga = await empaquetar(archivo, "archivo")
        archivos.append((campo, carga))
    return await pedir("POST", f"/interno/v1/delegacion/seguimiento/{solicitud_id}/archivo", cuenta, archivos=archivos)


@router.get("/comite/reintegros")
async def bandeja_reintegros(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"comite"})
    return await pedir("GET", "/interno/v1/comite/reintegros", cuenta)


@router.get("/comite/reintegros/{solicitud_id}")
async def detalle_reintegro(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"comite"})
    return await pedir("GET", f"/interno/v1/comite/reintegros/{solicitud_id}", cuenta)


@router.post("/comite/reintegros/{solicitud_id}/acuerdo")
async def acuerdo_reintegro(solicitud_id: int, acuerdo: str = Form(...), fecha: str = Form(...),
                            cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"comite"})
    return await pedir(
        "POST",
        f"/interno/v1/comite/reintegros/{solicitud_id}/acuerdo",
        cuenta,
        archivos=[("acuerdo", (None, acuerdo)), ("fecha", (None, fecha))],
    )


@router.get("/finanzas/reintegros")
async def bandeja_dinero(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas", "fiduciaria"})
    return await pedir("GET", "/interno/v1/finanzas/reintegros", cuenta)


@router.get("/finanzas/reintegros/{solicitud_id}")
async def detalle_dinero(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas", "fiduciaria"})
    return await pedir("GET", f"/interno/v1/finanzas/reintegros/{solicitud_id}", cuenta)


@router.post("/finanzas/reintegros/{solicitud_id}/cuenta")
async def cuenta_reintegro(solicitud_id: int, banco: str = Form(...), clabe: str = Form(...),
                           cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas", "fiduciaria"})
    return await pedir(
        "POST",
        f"/interno/v1/finanzas/reintegros/{solicitud_id}/cuenta",
        cuenta,
        archivos=[("banco", (None, banco)), ("clabe", (None, clabe))],
    )


@router.post("/finanzas/reintegros/{solicitud_id}/deposito")
async def deposito_reintegro(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas", "fiduciaria"})
    return await pedir("POST", f"/interno/v1/finanzas/reintegros/{solicitud_id}/deposito", cuenta)


@router.get("/juridica/reintegros")
async def bandeja_juridica(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"unidad_juridica"})
    return await pedir("GET", "/interno/v1/juridica/reintegros", cuenta)


@router.get("/juridica/reintegros/{solicitud_id}")
async def detalle_juridica(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"unidad_juridica"})
    return await pedir("GET", f"/interno/v1/juridica/reintegros/{solicitud_id}", cuenta)


@router.post("/solicitudes/{solicitud_id}/aviso")
async def guardar_aviso(solicitud_id: int, fecha: str = Form(...), cuenta: Cuenta = Depends(cuenta_actual)):
    _solicitante(cuenta)
    return await pedir("POST", f"/interno/v1/solicitudes/{solicitud_id}/aviso", cuenta, archivos=[("fecha", (None, fecha))])


@router.post("/solicitudes/{solicitud_id}/informe")
async def guardar_informe(solicitud_id: int, clave: str = Form(...), archivo: UploadFile | None = File(None),
                          cuenta: Cuenta = Depends(cuenta_actual)):
    _solicitante(cuenta)
    archivos = [("clave", (None, clave))]
    if archivo is not None and archivo.filename:
        campo, carga = await empaquetar(archivo, "archivo")
        archivos.append((campo, carga))
    return await pedir("POST", f"/interno/v1/solicitudes/{solicitud_id}/informe", cuenta, archivos=archivos)


@router.post("/seguimiento/solicitudes/{solicitud_id}/informe")
async def marcar_informe(solicitud_id: int, marca: str = Form(...), correccion: str = Form(""),
                         cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"seguimiento"})
    return await pedir(
        "POST",
        f"/interno/v1/seguimiento/solicitudes/{solicitud_id}/informe",
        cuenta,
        archivos=[("marca", (None, marca)), ("correccion", (None, correccion))],
    )


@router.post("/seguimiento/solicitudes/{solicitud_id}/cierre")
async def registrar_cierre(solicitud_id: int, tipo: str = Form(...), cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"seguimiento"})
    return await pedir("POST", f"/interno/v1/seguimiento/solicitudes/{solicitud_id}/cierre", cuenta, archivos=[("tipo", (None, tipo))])


@router.get("/seguimiento/archivo")
async def bandeja_pase(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"seguimiento"})
    return await pedir("GET", "/interno/v1/seguimiento/archivo", cuenta)


@router.get("/seguimiento/archivo/{solicitud_id}")
async def detalle_pase(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"seguimiento"})
    return await pedir("GET", f"/interno/v1/seguimiento/archivo/{solicitud_id}", cuenta)


@router.post("/seguimiento/archivo/{solicitud_id}")
async def pasar_archivo(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"seguimiento"})
    return await pedir("POST", f"/interno/v1/seguimiento/archivo/{solicitud_id}", cuenta)


@router.get("/archivo/solicitudes")
async def bandeja_archivo(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"gestion_documental", "uippe"})
    return await pedir("GET", "/interno/v1/archivo/solicitudes", cuenta)


@router.get("/archivo/solicitudes/{solicitud_id}")
async def detalle_archivo(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"gestion_documental", "uippe"})
    return await pedir("GET", f"/interno/v1/archivo/solicitudes/{solicitud_id}", cuenta)


@router.get("/indicadores")
async def indicadores(convocatoria_id: int | None = None, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"uippe"})
    if convocatoria_id is not None:
        return await pedir(
            "GET", "/interno/v1/indicadores", cuenta, params={"convocatoria_id": convocatoria_id},
        )
    respuesta = await Servicio.CONVOCATORIAS.solicitar("GET", "/interno/v1/convocatorias", cuenta)
    if respuesta.status_code != 200:
        return JSONResponse(status_code=respuesta.status_code, content=datos_json(respuesta))
    activas = [str(fila["id"]) for fila in datos_json(respuesta) if fila.get("estado") != "historica"]
    return await pedir(
        "GET", "/interno/v1/indicadores", cuenta, params={"activas": ",".join(activas) if activas else "ninguna"},
    )


@router.get("/ejercicios")
async def ejercicios(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"uippe"})
    convocatorias = await Servicio.CONVOCATORIAS.solicitar("GET", "/interno/v1/convocatorias", cuenta)
    conteos = await Servicio.EXPEDIENTE.solicitar("GET", "/interno/v1/ejercicios", cuenta)
    if convocatorias.status_code != 200:
        return JSONResponse(status_code=convocatorias.status_code, content=datos_json(convocatorias))
    if conteos.status_code != 200:
        return JSONResponse(status_code=conteos.status_code, content=datos_json(conteos))
    por_id = {fila["convocatoria_id"]: fila for fila in datos_json(conteos)}
    resultado = []
    for fila in datos_json(convocatorias):
        conteo = por_id.get(fila["id"], {})
        programas = fila.get("programas") or []
        aprobadas = conteo.get("aprobadas", 0)
        archivadas = conteo.get("archivadas", 0)
        resultado.append({
            "convocatoria_id": fila["id"],
            "titulo": fila["titulo"],
            "programa": programas[0]["clave"] if programas else conteo.get("programa", ""),
            "estado": fila["estado"],
            "lectura": fila.get("lectura", ""),
            "aprobadas": aprobadas,
            "archivadas": archivadas,
            "en_tramite": conteo.get("en_tramite", 0),
            "puede_cerrar": fila["estado"] == "publicada" and aprobadas > 0 and archivadas == aprobadas,
        })
    return resultado


@router.post("/indicadores/llevar")
async def llevar_indicadores(convocatoria_id: int | None = None, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"uippe"})
    params = {"convocatoria_id": convocatoria_id} if convocatoria_id is not None else None
    try:
        respuesta = await Servicio.EXPEDIENTE.solicitar(
            "POST", "/interno/v1/indicadores/llevar", cuenta, params=params, espera=300,
        )
    except httpx.HTTPError as exc:
        return JSONResponse(status_code=503, content={"detail": f"Expediente digital no responde: {exc.__class__.__name__}"})
    return JSONResponse(status_code=respuesta.status_code, content=datos_json(respuesta))


@router.post("/quejas")
async def presentar_queja(solicitud_id: int = Form(...), texto: str = Form(...), cuenta: Cuenta = Depends(cuenta_actual)):
    _solicitante(cuenta)
    return await pedir("POST", "/interno/v1/quejas", cuenta, archivos=[("solicitud_id", (None, str(solicitud_id))), ("texto", (None, texto))])


@router.get("/quejas")
async def listar_quejas(cuenta: Cuenta = Depends(cuenta_actual)):
    if cuenta.clase != "solicitante":
        exigir(cuenta, {"organo_control"})
    return await pedir("GET", "/interno/v1/quejas", cuenta)


@router.post("/quejas/{queja_id}/respuesta")
async def responder_queja(queja_id: int, respuesta: str = Form(...), cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"organo_control"})
    return await pedir("POST", f"/interno/v1/quejas/{queja_id}/respuesta", cuenta, archivos=[("respuesta", (None, respuesta))])


@router.get("/delegacion/pedidos")
async def bandeja_pedidos_delegacion(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    return await pedir("GET", "/interno/v1/delegacion/pedidos", cuenta)


@router.get("/delegacion/pedidos/{solicitud_id}")
async def detalle_pedido_delegacion(solicitud_id: int, orden: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    return await pedir("GET", f"/interno/v1/delegacion/pedidos/{solicitud_id}?orden={orden}", cuenta)


@router.post("/delegacion/pedidos/{solicitud_id}", status_code=201)
async def oficio_pedido_delegacion(solicitud_id: int, orden: str = Form(...), medio: str = Form(""),
                                    cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    archivos = [("orden", (None, orden)), ("medio", (None, medio)), ("emisor", (None, cuenta.nombre or ""))]
    return await pedir("POST", f"/interno/v1/delegacion/pedidos/{solicitud_id}", cuenta, archivos=archivos)


@router.get("/tecnica/pedidos")
async def bandeja_pedidos_tecnica(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica"})
    return await pedir("GET", "/interno/v1/tecnica/pedidos", cuenta)


@router.get("/tecnica/pedidos/{solicitud_id}")
async def detalle_pedido_tecnica(solicitud_id: int, orden: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica"})
    return await pedir("GET", f"/interno/v1/tecnica/pedidos/{solicitud_id}?orden={orden}", cuenta)


@router.post("/tecnica/pedidos/{solicitud_id}/turnar")
async def turnar_pedido_tecnica(solicitud_id: int, orden: str = Form(...), cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica"})
    return await pedir("POST", f"/interno/v1/tecnica/pedidos/{solicitud_id}/turnar", cuenta, archivos=[("orden", (None, orden))])


@router.get("/finanzas/pedidos")
async def bandeja_pedidos_finanzas(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas"})
    return await pedir("GET", "/interno/v1/finanzas/pedidos", cuenta)


@router.get("/finanzas/pedidos/{solicitud_id}")
async def detalle_pedido_finanzas(solicitud_id: int, orden: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas"})
    return await pedir("GET", f"/interno/v1/finanzas/pedidos/{solicitud_id}?orden={orden}", cuenta)


@router.post("/finanzas/pedidos/{solicitud_id}")
async def aviso_pedido_finanzas(solicitud_id: int, orden: str = Form(...), fecha: str = Form(...),
                                 archivo: UploadFile | None = File(None), cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas"})
    return await _aviso_pedido("finanzas", solicitud_id, orden, fecha, archivo, cuenta)


@router.get("/fiduciaria/pedidos")
async def bandeja_pedidos_fiduciaria(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"fiduciaria"})
    return await pedir("GET", "/interno/v1/fiduciaria/pedidos", cuenta)


@router.get("/fiduciaria/pedidos/{solicitud_id}")
async def detalle_pedido_fiduciaria(solicitud_id: int, orden: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"fiduciaria"})
    return await pedir("GET", f"/interno/v1/fiduciaria/pedidos/{solicitud_id}?orden={orden}", cuenta)


@router.post("/fiduciaria/pedidos/{solicitud_id}")
async def aviso_pedido_fiduciaria(solicitud_id: int, orden: str = Form(...), fecha: str = Form(...),
                                   archivo: UploadFile | None = File(None), cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"fiduciaria"})
    return await _aviso_pedido("fiduciaria", solicitud_id, orden, fecha, archivo, cuenta)


async def _aviso_pedido(puesto: str, solicitud_id: int, orden: str, fecha: str, archivo: UploadFile | None, cuenta: Cuenta):
    archivos = [("orden", (None, orden)), ("fecha", (None, fecha))]
    if archivo is not None and archivo.filename:
        nombre, empaque = await empaquetar(archivo, "archivo")
        archivos.append((nombre, empaque))
    return await pedir("POST", f"/interno/v1/{puesto}/pedidos/{solicitud_id}", cuenta, archivos=archivos)


@router.get("/finanzas/entregas")
async def bandeja_entregas(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas"})
    return await pedir("GET", "/interno/v1/finanzas/entregas", cuenta)


@router.get("/finanzas/entregas/{solicitud_id}")
async def detalle_entrega(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas"})
    return await pedir("GET", f"/interno/v1/finanzas/entregas/{solicitud_id}", cuenta)


@router.post("/finanzas/entregas/{solicitud_id}")
async def registrar_entrega(solicitud_id: int, fecha: str = Form(...), tipo: str = Form(...), monto: str = Form(...),
                            archivo: UploadFile | None = File(None), cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"administracion_finanzas"})
    return await _registrar_entrega("finanzas", solicitud_id, fecha, tipo, monto, archivo, cuenta)


@router.get("/fiduciaria/entregas")
async def bandeja_fiduciaria(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"fiduciaria"})
    return await pedir("GET", "/interno/v1/fiduciaria/entregas", cuenta)


@router.get("/fiduciaria/entregas/{solicitud_id}")
async def detalle_fiduciaria(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"fiduciaria"})
    return await pedir("GET", f"/interno/v1/fiduciaria/entregas/{solicitud_id}", cuenta)


@router.post("/fiduciaria/entregas/{solicitud_id}")
async def registrar_fiduciaria(solicitud_id: int, fecha: str = Form(...), tipo: str = Form(...), monto: str = Form(...),
                               archivo: UploadFile | None = File(None), cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"fiduciaria"})
    return await _registrar_entrega("fiduciaria", solicitud_id, fecha, tipo, monto, archivo, cuenta)


async def _registrar_entrega(puesto: str, solicitud_id: int, fecha: str, tipo: str, monto: str, archivo: UploadFile | None, cuenta: Cuenta):
    archivos = [("fecha", (None, fecha)), ("tipo", (None, tipo)), ("monto", (None, monto))]
    if archivo is not None and archivo.filename:
        campo, carga = await empaquetar(archivo, "archivo")
        archivos.append((campo, carga))
    return await pedir("POST", f"/interno/v1/{puesto}/entregas/{solicitud_id}", cuenta, archivos=archivos)


@router.post("/entregas/{entrega_id}/confirmar")
async def confirmar_entrega(entrega_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    _solicitante(cuenta)
    return await pedir("POST", f"/interno/v1/entregas/{entrega_id}/confirmar", cuenta)


@router.patch("/solicitudes/{solicitud_id}")
async def cambiar(solicitud_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    _solicitante(cuenta)
    await convocatoria_abierta(int(cuerpo.get("convocatoria_id") or 0), str(cuerpo.get("programa") or ""), cuenta)
    return await pedir("PATCH", f"/interno/v1/solicitudes/{solicitud_id}", cuenta, cuerpo)


@router.post("/solicitudes/{solicitud_id}/fo-pb-501-preliminar")
async def generar_501_preliminar(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    return await pedir("POST", f"/interno/v1/solicitudes/{solicitud_id}/fo-pb-501-preliminar", cuenta)


@router.post("/solicitudes/{solicitud_id}/archivos")
async def subir(
    solicitud_id: int,
    clase: str = Form(...),
    nombre: str = Form(""),
    persona_id: int = Form(0),
    archivo: UploadFile = File(...),
    cuenta: Cuenta = Depends(cuenta_actual),
):
    _solicitante(cuenta)
    campo, carga = await empaquetar(archivo, "archivo")
    return await pedir(
        "POST",
        f"/interno/v1/solicitudes/{solicitud_id}/archivos",
        cuenta,
        archivos=[
            ("clase", (None, clase)),
            ("nombre", (None, nombre)),
            ("persona_id", (None, str(persona_id))),
            (campo, carga),
        ],
    )


@router.get("/solicitudes/{solicitud_id}/archivos/{archivo_id}")
async def bajar(solicitud_id: int, archivo_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    return await pedir("GET", f"/interno/v1/solicitudes/{solicitud_id}/archivos/{archivo_id}", cuenta)


@router.post("/solicitudes/{solicitud_id}/poligono")
async def poligono(solicitud_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    _solicitante(cuenta)
    return await pedir("POST", f"/interno/v1/solicitudes/{solicitud_id}/poligono", cuenta, cuerpo)


@router.get("/solicitudes/{solicitud_id}/shapefile")
async def bajar_shapefile(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    return await pedir("GET", f"/interno/v1/solicitudes/{solicitud_id}/shapefile", cuenta)


@router.post("/solicitudes/{solicitud_id}/shapefile")
async def shapefile(
    solicitud_id: int,
    shp: UploadFile = File(...),
    shx: UploadFile = File(...),
    dbf: UploadFile = File(...),
    cuenta: Cuenta = Depends(cuenta_actual),
):
    _solicitante(cuenta)
    return await pedir(
        "POST",
        f"/interno/v1/solicitudes/{solicitud_id}/shapefile",
        cuenta,
        archivos=[
            await empaquetar(shp, "shp"),
            await empaquetar(shx, "shx"),
            await empaquetar(dbf, "dbf"),
        ],
    )


@router.post("/solicitudes/{solicitud_id}/dictamen-juridico")
async def dictamen_juridico(
    solicitud_id: int,
    procede: str = Form(...),
    documentos: str = Form("[]"),
    cuenta: Cuenta = Depends(cuenta_actual),
):
    """Saga idempotente: Dictaminación decide y escribe; Expediente custodia y proyecta."""
    exigir(cuenta, {"unidad_juridica"})
    try:
        marcas = json.loads(documentos or "[]")
    except json.JSONDecodeError as exc:
        raise HTTPException(status_code=422, detail="La revisión de documentos no se pudo leer") from exc
    if not isinstance(marcas, list):
        raise HTTPException(status_code=422, detail="La revisión de documentos no se pudo leer")
    try:
        contexto_resp = await Servicio.EXPEDIENTE.solicitar(
            "GET", f"/interno/v1/solicitudes/{solicitud_id}/dictamen-juridico/contexto", cuenta
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Expediente digital no responde") from exc
    if contexto_resp.status_code != 200:
        return _error_interno(contexto_resp)
    contexto = datos_json(contexto_resp)
    operacion = _operacion_dictamen(solicitud_id, contexto, procede, marcas, cuenta)
    try:
        acto_resp = await Servicio.DICTAMINACION.solicitar(
            "POST",
            "/interno/v1/dictamenes-juridicos",
            cuenta,
            {
                "contexto": contexto,
                "procede": procede,
                "documentos": marcas,
                "emisor": cuenta.nombre,
            },
            operacion_id=operacion,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Dictaminación no responde") from exc
    if acto_resp.status_code != 200:
        return _error_interno(acto_resp)
    acto = datos_json(acto_resp)
    try:
        proyeccion = {
            "operacion_id": operacion,
            "version": int(acto["version"]),
            "marca": acto["marca"],
            "estado": acto["estado"],
            "revision": acto["revision"],
            "criterio": acto.get("criterio") or "",
            "emisor": acto.get("emisor") or "",
        }
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Dictaminación no devolvió el acto jurídico") from exc
    try:
        proyeccion_resp = await Servicio.EXPEDIENTE.solicitar(
            "POST",
            f"/interno/v1/solicitudes/{solicitud_id}/dictamen-juridico/proyeccion",
            cuenta,
            proyeccion,
            servicio=True,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="El dictamen quedó registrado; reintente para materializarlo") from exc
    if proyeccion_resp.status_code != 200:
        raise HTTPException(status_code=503, detail="El dictamen quedó registrado; reintente para materializarlo")
    resultado = datos_json(proyeccion_resp)
    solicitud = resultado.get("solicitud")
    aplicada = resultado.get("proyeccion") or {}
    if not solicitud:
        raise HTTPException(status_code=502, detail="Expediente no devolvió la solicitud proyectada")
    if aplicada.get("documento_id"):
        try:
            confirmacion = await Servicio.DICTAMINACION.solicitar(
                "POST",
                f"/interno/v1/dictamenes-juridicos/{solicitud_id}/documento",
                cuenta,
                {
                    "documento_id": aplicada["documento_id"],
                    "ruta": aplicada.get("documento_ruta") or "",
                    "huella": aplicada.get("documento_huella") or "",
                },
                operacion_id=hashlib.sha256(f"{operacion}:doc".encode("utf-8")).hexdigest(),
                servicio=True,
            )
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail="El dictamen se materializó; reintente para confirmar el documento") from exc
        if confirmacion.status_code != 200:
            raise HTTPException(status_code=503, detail="El dictamen se materializó; reintente para confirmar el documento")
    try:
        detalle = await Servicio.EXPEDIENTE.solicitar("GET", f"/interno/v1/solicitudes/{solicitud_id}", cuenta)
    except httpx.HTTPError:
        detalle = None
    if detalle is not None and detalle.status_code == 200:
        return JSONResponse(status_code=200, content=datos_json(detalle))
    return JSONResponse(status_code=200, content=solicitud)


def _operacion_dictamen(solicitud_id: int, contexto: dict, procede: str, marcas: list, cuenta: Cuenta) -> str:
    datos = {
        "ruta": "dictamen-juridico",
        "solicitud_id": solicitud_id,
        "version": contexto.get("version", 0),
        "procede": (procede or "").strip().lower(),
        "documentos": marcas,
        "usuario": cuenta.id,
    }
    return hashlib.sha256(
        json.dumps(datos, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


def _error_interno(respuesta: httpx.Response) -> JSONResponse:
    if "application/json" in respuesta.headers.get("content-type", ""):
        try:
            return JSONResponse(status_code=respuesta.status_code, content=respuesta.json())
        except ValueError:
            pass
    return JSONResponse(status_code=respuesta.status_code, content={"detail": "Respuesta interna inválida"})


@router.put('/solicitudes/{solicitud_id}/revision-documental/borrador')
async def revision_documental_borrador(solicitud_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {'delegacion', 'unidad_juridica'})
    return await pedir('PUT', f'/interno/v1/solicitudes/{solicitud_id}/revision-documental/borrador', cuenta, cuerpo)


@router.post("/solicitudes/{solicitud_id}/dictamen-tecnico")
async def dictamen_tecnico(
    solicitud_id: int,
    marca: str = Form(...),
    superficie_factible: str = Form(""),
    justificacion_superficie: str = Form(""),
    fundamentacion: str = Form(""),
    excepciones: str = Form(""),
    superficie_arbolada: str = Form(""),
    anp_federal: str = Form(""),
    aprovechamiento_permitido: str = Form(""),
    sobreposicion_gabinete: str = Form(""),
    puntuacion: str = Form(""),
    conceptos: str = Form(""),
    cuenta: Cuenta = Depends(cuenta_actual),
):
    """Saga idempotente del acto técnico: Dictaminación decide y Expediente materializa."""
    exigir(cuenta, {"area_tecnica"})
    datos = {
        "marca": marca,
        "superficie_factible": superficie_factible,
        "justificacion_superficie": justificacion_superficie,
        "fundamentacion": fundamentacion,
        "excepciones": excepciones,
        "superficie_arbolada": superficie_arbolada,
        "anp_federal": anp_federal,
        "aprovechamiento_permitido": aprovechamiento_permitido,
        "sobreposicion_gabinete": sobreposicion_gabinete,
        "puntuacion": puntuacion,
        "conceptos": conceptos,
        "emisor": cuenta.nombre,
    }
    try:
        contexto_resp = await Servicio.EXPEDIENTE.solicitar(
            "GET", f"/interno/v1/solicitudes/{solicitud_id}/dictamen-tecnico/contexto", cuenta
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Expediente digital no responde") from exc
    if contexto_resp.status_code != 200:
        return _error_interno(contexto_resp)
    contexto = datos_json(contexto_resp)
    operacion = _operacion_acto("dictamen-tecnico", solicitud_id, contexto, datos, cuenta)
    try:
        acto_resp = await Servicio.DICTAMINACION.solicitar(
            "POST", "/interno/v1/dictamenes-tecnicos", cuenta, {"contexto": contexto, **datos},
            operacion_id=operacion,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Dictaminación no responde") from exc
    if acto_resp.status_code != 200:
        return _error_interno(acto_resp)
    acto = datos_json(acto_resp)
    try:
        proyeccion = {
            "operacion_id": operacion,
            "version": int(acto["version"]),
            "marca": acto["marca"],
            "estado": acto["estado"],
            "gabinete": acto["gabinete"],
            "superficie": acto["superficie"],
            "justificacion": acto["justificacion"],
            "fundamentacion": acto["fundamentacion"],
            "excepciones": acto["excepciones"],
            "emisor": acto["emisor"],
            "responsable_id": acto.get("responsable_id") or 0,
        }
    except (KeyError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Dictaminación no devolvió el acto técnico") from exc
    try:
        proyeccion_resp = await Servicio.EXPEDIENTE.solicitar(
            "POST", f"/interno/v1/solicitudes/{solicitud_id}/dictamen-tecnico/proyeccion",
            cuenta, proyeccion, servicio=True,
        )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="El dictamen quedó registrado; reintente para materializarlo") from exc
    if proyeccion_resp.status_code != 200:
        raise HTTPException(status_code=503, detail="El dictamen quedó registrado; reintente para materializarlo")
    resultado = datos_json(proyeccion_resp)
    aplicada = resultado.get("proyeccion") or {}
    if aplicada.get("documento_id"):
        try:
            confirmacion = await Servicio.DICTAMINACION.solicitar(
                "POST", f"/interno/v1/dictamenes-tecnicos/{solicitud_id}/documento", cuenta,
                {"documento_id": aplicada["documento_id"], "ruta": aplicada.get("documento_ruta") or "",
                 "huella": aplicada.get("documento_huella") or ""},
                operacion_id=hashlib.sha256(f"{operacion}:doc".encode("utf-8")).hexdigest(),
                servicio=True,
            )
        except httpx.HTTPError as exc:
            raise HTTPException(status_code=503, detail="El dictamen se materializó; reintente para confirmar el documento") from exc
        if confirmacion.status_code != 200:
            raise HTTPException(status_code=503, detail="El dictamen se materializó; reintente para confirmar el documento")
    try:
        detalle = await Servicio.EXPEDIENTE.solicitar("GET", f"/interno/v1/solicitudes/{solicitud_id}", cuenta)
    except httpx.HTTPError:
        detalle = None
    if detalle is not None and detalle.status_code == 200:
        return JSONResponse(status_code=200, content=datos_json(detalle))
    return JSONResponse(status_code=200, content=resultado.get("solicitud") or {})


def _operacion_acto(tipo: str, solicitud_id: int, contexto: dict, datos: dict, cuenta: Cuenta) -> str:
    contenido = {
        "ruta": tipo, "solicitud_id": solicitud_id, "version": contexto.get("version", 0),
        "datos": datos, "usuario": cuenta.id,
    }
    return hashlib.sha256(
        json.dumps(contenido, sort_keys=True, ensure_ascii=False, default=str).encode("utf-8")
    ).hexdigest()


@router.post("/solicitudes/{solicitud_id}/comprobante")
async def comprobante(solicitud_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    return await pedir("POST", f"/interno/v1/solicitudes/{solicitud_id}/comprobante", cuenta, {**cuerpo, "quien_recibio": cuenta.nombre})


async def plazo_convocatoria(convocatoria_id: int, cuenta: Cuenta) -> str:
    fila = await obtener_convocatoria(convocatoria_id, cuenta, "La convocatoria no está disponible")
    fin = fila.get("vigencia_fin")
    if not fin:
        raise HTTPException(status_code=422, detail="La convocatoria no tiene fecha de cierre")
    return fin


@router.post("/solicitudes/{solicitud_id}/correccion")
async def correccion(solicitud_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    actual = await pedir("GET", f"/interno/v1/solicitudes/{solicitud_id}", cuenta)
    if actual.status_code != 200:
        return actual
    datos = json.loads(actual.body)
    plazo = await plazo_convocatoria(int(datos["convocatoria_id"]), cuenta)
    return await pedir("POST", f"/interno/v1/solicitudes/{solicitud_id}/correccion", cuenta, {**cuerpo, "fecha_limite": plazo})


@router.post("/solicitudes/{solicitud_id}/enviar")
async def enviar(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    _solicitante(cuenta)
    actual = await pedir("GET", f"/interno/v1/solicitudes/{solicitud_id}", cuenta)
    if actual.status_code != 200:
        return actual
    datos = json.loads(actual.body)
    documentos = await convocatoria_abierta(datos["convocatoria_id"], datos["programa"], cuenta)
    return await pedir(
        "POST",
        f"/interno/v1/solicitudes/{solicitud_id}/enviar",
        cuenta,
        {"documentos": documentos},
    )


@router.get("/catalogos/codigo-postal/{codigo}")
async def catalogo_codigo_postal(codigo: str, cuenta: Cuenta = Depends(cuenta_actual)):
    return await pedir("GET", f"/interno/v1/catalogos/codigo-postal/{codigo}", cuenta)


@router.get("/comision/integracion")
async def integracion_comision(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica", "comite"})
    return await Servicio.DICTAMINACION.reenviar(
        "GET", "/interno/v1/comisiones-psahem/integracion", cuenta
    )


@router.post("/comision/verificaciones")
async def verificar_comision(cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica"})
    return await Servicio.DICTAMINACION.reenviar(
        "POST", "/interno/v1/comisiones-psahem/verificaciones", cuenta, cuerpo
    )


@router.get("/comision/verificaciones/{solicitud_id}")
async def consultar_comision(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica", "comite"})
    return await Servicio.DICTAMINACION.reenviar(
        "GET", f"/interno/v1/comisiones-psahem/verificaciones/{solicitud_id}", cuenta
    )


@router.get("/comision/verificaciones/{solicitud_id}/historial")
async def historial_comision(solicitud_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica", "comite"})
    return await Servicio.DICTAMINACION.reenviar(
        "GET", f"/interno/v1/comisiones-psahem/verificaciones/{solicitud_id}/historial", cuenta
    )
