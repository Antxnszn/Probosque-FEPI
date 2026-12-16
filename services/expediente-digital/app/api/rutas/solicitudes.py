from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.api.dependencias import actor, exige, exige_identidad, exige_lista, exigir_vista
from app.api.presentacion import serializar
from app.aplicacion import solicitudes as casos
from app.contratos.parametros import ConsultaParametros, LecturaParametros
from app.contratos.propuestas import VistaPrograma
from app.contratos.solicitudes import (
    BorradorRevision,
    CitaVisitaEntrada,
    ComprobanteEntrada,
    ConsultaRequisitosEntrada,
    CorreccionEntrada,
    EnvioEntrada,
    InformeVisitaEntrada,
    PoligonoEntrada,
    SolicitudEntrada,
    SuperficieAsignadaEntrada,
    ValidacionSuperficieEntrada,
)
from app.general.acceso_documentos import puede_bajar
from app.infraestructura.base_datos import sesion
from app.infraestructura.clientes import dictaminacion
from app.infraestructura.clientes.propuestas import propuestas
from app.infraestructura.documentos.shapefile import paquete as paquete_shapefile
from app.infraestructura.geometria import carpeta_solicitud
from app.infraestructura.persistencia.presupuesto import saldos_disponibles
from app.infraestructura.persistencia.solicitudes import carga, para_parametros, para_propuesta

router = APIRouter(prefix="/interno/v1", tags=["solicitudes"])



@router.put('/solicitudes/{solicitud_id}/revision-documental/borrador')
def revision_borrador(solicitud_id: int, cuerpo: BorradorRevision, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {'delegacion', 'unidad_juridica'})
    if not quien['id']:
        raise HTTPException(status_code=403, detail='Falta la identidad del responsable')
    return serializar(casos.revision_borrador(db, solicitud_id, cuerpo, quien), quien)
@router.get("/solicitudes")
def listar(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return [serializar(fila, quien) for fila in casos.listar(db, quien)]
@router.get("/listas/propuesta", response_model=dict[str, VistaPrograma])
def propuesta_listas(convocatoria_id: int | None = None, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_lista(quien)
    return propuestas(para_propuesta(db, convocatoria_id), saldos_disponibles(db))


@router.get("/listas/solicitudes")
def listar_listas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_lista(quien)
    return [serializar(fila, quien) for fila in casos.listar_listas(db, quien)]
@router.put("/listas/solicitudes/{solicitud_id}/superficie")
def asignar_superficie(solicitud_id: int, cuerpo: SuperficieAsignadaEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_lista(quien)
    return serializar(casos.asignar_superficie(db, solicitud_id, cuerpo, quien), quien)
@router.post("/solicitudes/requisitos-documentales")
def consultar_requisitos(cuerpo: ConsultaRequisitosEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"solicitante"})
    return casos.consultar_requisitos(db, cuerpo, quien)
@router.post("/solicitudes")
def crear(cuerpo: SolicitudEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"solicitante"})
    return serializar(casos.crear(db, cuerpo, quien), quien)
@router.get("/solicitudes/{solicitud_id}")
def detalle(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    fila, folio = casos.detalle(db, solicitud_id, quien)
    datos = serializar(fila, quien)
    if folio:
        datos["folio_propuesto"] = folio
    return datos
@router.patch("/solicitudes/{solicitud_id}")
def cambiar(
    solicitud_id: int,
    cuerpo: SolicitudEntrada,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    return serializar(casos.cambiar(db, solicitud_id, cuerpo, quien), quien)
@router.post("/solicitudes/{solicitud_id}/archivos")
def subir(
    solicitud_id: int,
    clase: str = Form(...),
    nombre: str = Form(""),
    persona_id: int = Form(0),
    archivo: UploadFile = File(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    return serializar(casos.subir(db, solicitud_id, clase, nombre, persona_id, archivo, quien), quien)
@router.get("/solicitudes/{solicitud_id}/archivos/{archivo_id}")
def bajar(solicitud_id: int, archivo_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    fila = carga(db, solicitud_id)
    if fila is None:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    archivo = next((item for item in fila.documentos if item.id == archivo_id), None)
    if archivo is None or not puede_bajar(fila, archivo, quien):
        raise HTTPException(status_code=404, detail="El archivo no está")
    return FileResponse(carpeta_solicitud(fila.id) / archivo.ruta, filename=archivo.nombre or "documento.pdf")


@router.post("/solicitudes/{solicitud_id}/fo-pb-501-preliminar")
def generar_501_preliminar(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    return casos.generar_501_preliminar(db, solicitud_id, quien)
@router.get("/solicitudes/{solicitud_id}/shapefile")
def bajar_shapefile(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    fila = casos.vista(carga(db, solicitud_id), quien)
    contenido = paquete_shapefile(fila.id)
    if contenido is None:
        raise HTTPException(status_code=404, detail="Esta solicitud no tiene shapefile")
    return Response(
        content=contenido,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="predio-{fila.id}.zip"'},
    )
@router.post("/solicitudes/{solicitud_id}/poligono")
def poligono(
    solicitud_id: int,
    cuerpo: PoligonoEntrada,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    return serializar(casos.poligono(db, solicitud_id, cuerpo, quien), quien)


@router.post("/solicitudes/{solicitud_id}/shapefile")
def shapefile(
    solicitud_id: int,
    shp: UploadFile = File(...),
    shx: UploadFile = File(...),
    dbf: UploadFile = File(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    return serializar(casos.shapefile(db, solicitud_id, shp, shx, dbf, quien), quien)


@router.post("/solicitudes/{solicitud_id}/dictamen-juridico")
def dictamen_juridico(
    solicitud_id: int,
    procede: str = Form(...),
    documentos: str = Form("[]"),
    emisor: str = Form(""),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"unidad_juridica"})
    return serializar(casos.dictamen_juridico(db, solicitud_id, procede, documentos, emisor, quien), quien)

@router.post("/solicitudes/{solicitud_id}/parametros", response_model=LecturaParametros)
def parametros_visita(
    solicitud_id: int, cuerpo: ConsultaParametros, db: Session = Depends(sesion), quien: dict = Depends(actor),
):
    fila = exigir_vista(para_parametros(db, solicitud_id), quien)
    return dictaminacion.parametros(fila, cuerpo.medicion)



@router.get('/solicitudes/{solicitud_id}/informe-visita')
def consultar_informe_visita(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {'delegacion', 'area_tecnica', 'coordinacion_delegaciones', 'unidad_juridica', 'comite', 'super_admin'})
    return casos.leer_informe(casos.vista(carga(db, solicitud_id), quien))
@router.put('/solicitudes/{solicitud_id}/informe-visita')
def guardar_informe_visita(solicitud_id: int, cuerpo: InformeVisitaEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_identidad(quien, {"delegacion"})
    return casos.guardar_informe_visita(db, solicitud_id, cuerpo, quien)
@router.post('/solicitudes/{solicitud_id}/informe-visita/shapefile')
def shapefile_visita(
    solicitud_id: int,
    shp: UploadFile = File(...),
    shx: UploadFile = File(...),
    dbf: UploadFile = File(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige_identidad(quien, {"delegacion"})
    return casos.aplicar_shapefile_visita(db, solicitud_id, shp, shx, dbf, quien)
@router.post('/solicitudes/{solicitud_id}/informe-visita/poligono')
def poligono_visita(solicitud_id: int, cuerpo: PoligonoEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_identidad(quien, {"delegacion"})
    return casos.aplicar_poligono_visita(db, solicitud_id, cuerpo, quien)
@router.post('/solicitudes/{solicitud_id}/informe-visita/documentos')
def documento_informe_visita(solicitud_id: int, tipo: str = Form(...), archivo: UploadFile = File(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_identidad(quien, {"delegacion"})
    return casos.guardar_documento_informe(db, solicitud_id, tipo, archivo, quien)

@router.post("/solicitudes/{solicitud_id}/validacion-superficie/calcular")
def calcular_superficie(solicitud_id: int, cuerpo: ValidacionSuperficieEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_identidad(quien, {"delegacion"})
    return casos.calcular_superficie(db, solicitud_id, cuerpo, quien)
@router.post("/solicitudes/{solicitud_id}/validacion-superficie/evidencia")
def evidencia_visita(solicitud_id: int, archivo: UploadFile = File(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_identidad(quien, {"delegacion"})
    return serializar(casos.guardar_evidencia(db, solicitud_id, archivo, quien), quien)
@router.put("/solicitudes/{solicitud_id}/validacion-superficie")
def validar_superficie(solicitud_id: int, cuerpo: ValidacionSuperficieEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_identidad(quien, {"delegacion"})
    return casos.validar_superficie(db, solicitud_id, cuerpo, quien)
@router.post("/solicitudes/{solicitud_id}/dictamen-tecnico")
def dictamen_tecnico(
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
    emisor: str = Form(""),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"area_tecnica"})
    fila = casos.dictamen_tecnico(
        db,
        solicitud_id,
        marca=marca,
        superficie_factible=superficie_factible,
        justificacion_superficie=justificacion_superficie,
        fundamentacion=fundamentacion,
        excepciones=excepciones,
        superficie_arbolada=superficie_arbolada,
        anp_federal=anp_federal,
        aprovechamiento_permitido=aprovechamiento_permitido,
        sobreposicion_gabinete=sobreposicion_gabinete,
        puntuacion=puntuacion,
        conceptos=conceptos,
        emisor=emisor,
        quien=quien,
    )
    return serializar(fila, quien)
@router.put('/solicitudes/{solicitud_id}/visita')
def programar_visita(solicitud_id: int, cuerpo: CitaVisitaEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {'area_tecnica'})
    if not quien['id']:
        raise HTTPException(status_code=403, detail='Falta la identidad del responsable')
    return serializar(casos.programar_visita(db, solicitud_id, cuerpo, quien), quien)
@router.post("/solicitudes/{solicitud_id}/comprobante")
def guardar_comprobante(
    solicitud_id: int,
    cuerpo: ComprobanteEntrada,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    return serializar(casos.guardar_comprobante(db, solicitud_id, cuerpo, quien), quien)
@router.post("/solicitudes/{solicitud_id}/correccion")
def pedir_correccion(
    solicitud_id: int,
    cuerpo: CorreccionEntrada,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    exige(quien, {"delegacion"})
    return serializar(casos.pedir_correccion(db, solicitud_id, cuerpo, quien), quien)
@router.post("/solicitudes/{solicitud_id}/enviar")
def enviar(
    solicitud_id: int,
    cuerpo: EnvioEntrada,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    return serializar(casos.enviar(db, solicitud_id, cuerpo, quien), quien)