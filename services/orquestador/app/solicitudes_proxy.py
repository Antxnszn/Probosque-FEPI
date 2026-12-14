import json

import httpx
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import JSONResponse, Response

from app.config import settings
from app.convocatorias_proxy import cabeceras, empaquetar, poner_nombres, reenviar
from app.modelos import Cuenta
from app.seguridad import cuenta_actual, exigir

router = APIRouter(prefix="/api/tramite/v1", tags=["solicitudes"])


def _solicitante(cuenta: Cuenta) -> None:
    if cuenta.clase != "solicitante":
        raise HTTPException(status_code=403, detail="Solo quien solicita puede modificar su solicitud")


async def pedir(
    method: str,
    ruta: str,
    cuenta: Cuenta | None,
    cuerpo: dict | None = None,
    archivos: list[tuple] | None = None,
) -> Response:
    try:
        async with httpx.AsyncClient(timeout=60) as cliente:
            opciones: dict = {"headers": cabeceras(cuenta)}
            if cuerpo is not None:
                opciones["json"] = cuerpo
            if archivos is not None:
                opciones["files"] = archivos
            respuesta = await cliente.request(method, f"{settings.expediente_digital_url}{ruta}", **opciones)
    except httpx.HTTPError as exc:
        return JSONResponse(status_code=503, content={"detail": f"Expediente digital no responde: {exc.__class__.__name__}"})
    tipo = respuesta.headers.get("content-type", "")
    if "application/json" in tipo:
        datos = respuesta.json()
        if respuesta.status_code < 300:
            datos = poner_nombres(datos)
        return JSONResponse(status_code=respuesta.status_code, content=datos)
    cabecera = {}
    if respuesta.headers.get("content-disposition"):
        cabecera["content-disposition"] = respuesta.headers["content-disposition"]
    return Response(content=respuesta.content, status_code=respuesta.status_code, media_type=tipo, headers=cabecera)


async def convocatoria_abierta(convocatoria_id: int, programa: str, cuenta: Cuenta) -> list[str]:
    try:
        async with httpx.AsyncClient(timeout=30) as cliente:
            respuesta = await cliente.get(
                f"{settings.convocatorias_url}/interno/v1/convocatorias/{convocatoria_id}",
                headers=cabeceras(cuenta),
            )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Convocatorias no responde") from exc
    if respuesta.status_code != 200:
        raise HTTPException(status_code=404, detail="La convocatoria no está publicada")
    fila = respuesta.json()
    from app.convocatorias_proxy import aplicar_lectura

    aplicar_lectura(fila)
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


@router.get("/comite/convocatorias/{convocatoria_id}/lista")
async def lista_comite(convocatoria_id: int, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"comite"})
    return await pedir("GET", f"/interno/v1/comite/convocatorias/{convocatoria_id}/lista", cuenta)


@router.post("/comite/convocatorias/{convocatoria_id}/listas")
async def publicar_listas_convocatoria(convocatoria_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"comite"})
    programa = str((cuerpo or {}).get("programa") or "").strip().upper()
    try:
        async with httpx.AsyncClient(timeout=60) as cliente:
            consulta = await cliente.get(
                f"{settings.convocatorias_url}/interno/v1/convocatorias/{convocatoria_id}",
                headers=cabeceras(cuenta),
            )
    except httpx.HTTPError:
        return JSONResponse(status_code=503, content={"detail": "Convocatorias no responde"})
    if consulta.status_code != 200:
        detalle = "La convocatoria no existe"
        if "application/json" in consulta.headers.get("content-type", ""):
            detalle = consulta.json().get("detail") or detalle
        return JSONResponse(status_code=consulta.status_code, content={"detail": detalle})
    fila = consulta.json()
    if fila.get("estado") != "publicada":
        return JSONResponse(status_code=409, content={"detail": "La convocatoria todavía no está publicada"})
    claves = {item.get("clave") for item in fila.get("programas") or []}
    if programa not in claves:
        return JSONResponse(status_code=422, content={"detail": "Ese programa no está en la convocatoria"})
    try:
        async with httpx.AsyncClient(timeout=60) as cliente:
            hecha = await cliente.post(
                f"{settings.expediente_digital_url}/interno/v1/comite/convocatorias/{convocatoria_id}/publicar-listas",
                headers=cabeceras(cuenta),
                json=cuerpo,
            )
    except httpx.HTTPError:
        return JSONResponse(status_code=503, content={"detail": "Expediente digital no responde"})
    if hecha.status_code >= 300:
        detalle = "No se pudo publicar la lista"
        if "application/json" in hecha.headers.get("content-type", ""):
            detalle = hecha.json().get("detail") or detalle
        return JSONResponse(status_code=hecha.status_code, content={"detail": detalle})
    return await reenviar("POST", f"/interno/v1/convocatorias/{convocatoria_id}/listas", cuenta, hecha.json())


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
    exigir(cuenta, {"administracion_finanzas"})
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
                           documento_bancario: UploadFile | None = File(None), banco: str = Form(""),
                           cuenta_bancaria: str = Form("", alias="cuenta"), clabe: str = Form(""),
                           cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"area_tecnica"})
    archivos = [("instrumento", (None, instrumento)), ("banco", (None, banco)), ("cuenta", (None, cuenta_bancaria)), ("clabe", (None, clabe))]
    for carga, campo in ((archivo, "archivo"), (metas, "metas"), (asesor, "asesor"), (documento_bancario, "documento_bancario")):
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


@router.post("/seguimiento/solicitudes/{solicitud_id}/verificacion")
async def guardar_verificacion(solicitud_id: int, clave: str = Form(...), archivo: UploadFile | None = File(None),
                               cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"seguimiento"})
    archivos = [("clave", (None, clave))]
    if archivo is not None and archivo.filename:
        campo, carga = await empaquetar(archivo, "archivo")
        archivos.append((campo, carga))
    return await pedir("POST", f"/interno/v1/seguimiento/solicitudes/{solicitud_id}/verificacion", cuenta, archivos=archivos)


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


@router.get("/archivo/solicitudes")
async def bandeja_archivo(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"gestion_documental", "uippe"})
    return await pedir("GET", "/interno/v1/archivo/solicitudes", cuenta)


@router.get("/indicadores")
async def indicadores(cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"uippe"})
    return await pedir("GET", "/interno/v1/indicadores", cuenta)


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
    exigir(cuenta, {"unidad_juridica"})
    return await pedir(
        "POST",
        f"/interno/v1/solicitudes/{solicitud_id}/dictamen-juridico",
        cuenta,
        archivos=[("procede", (None, procede)), ("documentos", (None, documentos)), ("emisor", (None, cuenta.nombre))],
    )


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
    cuenta: Cuenta = Depends(cuenta_actual),
):
    exigir(cuenta, {"area_tecnica"})
    return await pedir(
        "POST",
        f"/interno/v1/solicitudes/{solicitud_id}/dictamen-tecnico",
        cuenta,
        archivos=[("marca", (None, marca)), ("superficie_factible", (None, superficie_factible)),
                  ("justificacion_superficie", (None, justificacion_superficie)), ("fundamentacion", (None, fundamentacion)),
                  ("excepciones", (None, excepciones)), ("superficie_arbolada", (None, superficie_arbolada)),
                  ("anp_federal", (None, anp_federal)), ("aprovechamiento_permitido", (None, aprovechamiento_permitido)),
                  ("sobreposicion_gabinete", (None, sobreposicion_gabinete)), ("emisor", (None, cuenta.nombre))],
    )


@router.post("/solicitudes/{solicitud_id}/comprobante")
async def comprobante(solicitud_id: int, cuerpo: dict, cuenta: Cuenta = Depends(cuenta_actual)):
    exigir(cuenta, {"delegacion"})
    return await pedir("POST", f"/interno/v1/solicitudes/{solicitud_id}/comprobante", cuenta, {**cuerpo, "quien_recibio": cuenta.nombre})


async def plazo_convocatoria(convocatoria_id: int, cuenta: Cuenta) -> str:
    try:
        async with httpx.AsyncClient(timeout=30) as cliente:
            respuesta = await cliente.get(
                f"{settings.convocatorias_url}/interno/v1/convocatorias/{convocatoria_id}",
                headers=cabeceras(cuenta),
            )
    except httpx.HTTPError as exc:
        raise HTTPException(status_code=503, detail="Convocatorias no responde") from exc
    if respuesta.status_code != 200:
        raise HTTPException(status_code=404, detail="La convocatoria no está disponible")
    fin = (respuesta.json() or {}).get("vigencia_fin")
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
