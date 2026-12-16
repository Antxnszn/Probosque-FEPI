import json
import re
import os
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo
from uuid import uuid4

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field, StrictFloat, StrictInt, StrictStr
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.actor import actor, exige
from app.acuse import asignar_prefolio, completar_acuse, escribir_acuse, escribir_acuse_recepcion, texto_fecha, pdf_de_lineas, PROGRAMAS
from app.nombres import titulo_de, uniformar_nombres
from app.formato_501 import extraer_datos, renderizar_501
from app.formato_llenado import CLASES as CLASES_LLENADO, actualizar_501, escribir_formatos
from app.db import sesion
from app.geometria import a_wkt, anillo, carpeta_solicitud, escribir_shapefile, leer_shapefile, superficie_ha, vertices_de
from app.modelos import DELEGACIONES, ContratoExpediente, DocumentoSolicitud, PersonaSolicitud, Refrendo, Solicitud
from app.superficie import limite_superficie, numero_superficie, resumen_superficie, superficie_declarada
from app.requisitos_documentales import requisitos_documentales
from app.revision_documental import publico, comunicaciones, guardar_borradores, finalizar
from app.informe_visita import TITULOS as TITULOS_VISITA, validar as validar_informe_visita

router = APIRouter(prefix="/interno/v1", tags=["solicitudes"])

TIPOS = {"persona_fisica", "persona_juridica", "nucleo_agrario"}
IDENTIFICACIONES = {"ine", "pasaporte", "otra"}
ESTADOS_CIVILES = {"Soltero(a)", "Casado(a)", "Unión libre", "Divorciado(a)", "Viudo(a)", "Separado(a)"}
GRADOS_ESTUDIO = {"Sin escolaridad", "Primaria", "Secundaria", "Preparatoria", "Técnico", "Licenciatura", "Posgrado"}
PAPELES = {
    "titular",
    "segunda",
    "denominacion",
    "apoderado",
    "presidencia",
    "secretaria",
    "tesoreria",
    "otorgante",
    "representante",
    "testigo_1",
    "testigo_2",
}
CARTA = {"otorgante", "representante", "testigo_1", "testigo_2"}
OBLIGADOS = {
    "persona_fisica": {"titular"},
    "persona_juridica": {"titular"},
    "nucleo_agrario": {"titular", "secretaria", "tesoreria"},
}
CONSULTA = {"convocatorias", "coordinacion_delegaciones", "super_admin"}
ETIQUETAS = {"", "propietario", "poseedor", "nucleo_agrario", "sociedad", "otro"}
GRUPOS = {
    "",
    "mujeres_pueblos_indigenas",
    "afromexicanas",
    "enfermedades_cronicas",
    "victimas",
    "repatriadas",
    "cuidadoras",
    "ninguno",
}
ANIOS_REFRENDO = {2023, 2024, 2025}
CAMPOS_PERSONA = (
    "cargo",
    "primer_apellido",
    "segundo_apellido",
    "fecha_nacimiento",
    "sexo",
    "estado_civil",
    "grado_estudios",
    "folio_identificacion",
    "nacionalidad",
    "entidad_nacimiento",
    "curp",
    "telefono_fijo",
    "celular",
    "correo",
    "red_social",
    "calle",
    "numero_exterior",
    "numero_interior",
    "entre_calles",
    "y_calle",
    "referencia_domicilio",
    "colonia",
    "localidad_domicilio",
    "municipio_domicilio",
    "entidad_domicilio",
    "codigo_postal",
)


class PersonaEntrada(BaseModel):
    papel: str
    nombre: str
    cargo: str = ""
    tipo_identificacion: str = ""
    sin_domicilio: bool = False
    primer_apellido: str = ""
    segundo_apellido: str = ""
    fecha_nacimiento: date | None = None
    sexo: str = ""
    estado_civil: str = ""
    grado_estudios: str = ""
    folio_identificacion: str = ""
    nacionalidad: str = ""
    entidad_nacimiento: str = ""
    curp: str = ""
    telefono_fijo: str = ""
    celular: str = ""
    correo: str = ""
    red_social: str = ""
    calle: str = ""
    numero_exterior: str = ""
    numero_interior: str = ""
    entre_calles: str = ""
    y_calle: str = ""
    referencia_domicilio: str = ""
    colonia: str = ""
    localidad_domicilio: str = ""
    municipio_domicilio: str = ""
    entidad_domicilio: str = ""
    codigo_postal: str = ""


class RefrendoEntrada(BaseModel):
    anio: int
    folio: str = ""


class SolicitudEntrada(BaseModel):
    convocatoria_id: int
    programa: str
    tipo: str
    municipio: str
    delegacion: str
    personas: list[PersonaEntrada]
    etiqueta: str = ""
    grupo: str = ""
    documentacion_en_probosque: bool = False
    declaratoria_sin_litigio: bool = False
    aviso_privacidad: bool = False
    nombre_predio: str = ""
    localidad: str = ""
    programa_manejo: bool = False
    tiene_certificado: bool = False
    tipo_certificado: str = ""
    datos_tecnicos: dict[str, str] = Field(default_factory=dict)
    refrendos: list[RefrendoEntrada] = []


class PoligonoEntrada(BaseModel):
    vertices: list[dict]


class CitaVisitaEntrada(BaseModel):
    fecha: date
    lugar: str
    hora: str = ""
    tecnico: str = ""
    indicaciones: str = ""
    responsable_nombre: str = ""


class InformeVisitaEntrada(BaseModel):
    version: int = Field(ge=0)
    estado: str = 'borrador'
    fecha_visita: date | None = None
    tecnico: str = Field(default='', max_length=200)
    observaciones: str = Field(default='', max_length=4000)
    datos: dict = Field(default_factory=dict)
    documentos: list[int] = Field(default_factory=list)
    responsable_nombre: str = ""


class ValidacionSuperficieEntrada(BaseModel):
    comprobada: StrictStr | StrictInt | StrictFloat | None = None
    observaciones: str = ""


class EnvioEntrada(BaseModel):
    documentos: list[str] = []


class ConsultaRequisitosEntrada(BaseModel):
    solicitud_id: int | None = None
    solicitud: dict
    documentos: list[str] = []


class MarcaDocumento(BaseModel):
    archivo_id: int
    correcto: bool
    nota: str = ""
    nota_subsanacion: str = ""
    version: int = 0


class BorradorMarca(BaseModel):
    archivo_id: int
    correcto: bool | None = None
    nota: str = ""
    nota_subsanacion: str = ""
    version: int = 0


class BorradorRevision(BaseModel):
    documentos: list[BorradorMarca]


class ComprobanteEntrada(BaseModel):
    folio: str = ""
    quien_recibio: str = ""
    fecha_recepcion: date | None = None
    observaciones: str = ""
    lugar_visita: str = ""
    fecha_visita: date
    documentos: list[MarcaDocumento] = []


class CorreccionEntrada(BaseModel):
    correccion: str = ""
    fecha_limite: date
    origen: str = ""
    documentos: list[MarcaDocumento] = []


def carga(db: Session, solicitud_id: int) -> Solicitud | None:
    return db.scalar(
        select(Solicitud)
        .options(selectinload(Solicitud.personas), selectinload(Solicitud.documentos), selectinload(Solicitud.refrendos), selectinload(Solicitud.resolucion), selectinload(Solicitud.contrato).selectinload(ContratoExpediente.compromisos), selectinload(Solicitud.entregas), selectinload(Solicitud.quejas))
        .where(Solicitud.id == solicitud_id)
    )


def _par_poligonos(fila: Solicitud) -> tuple[dict | None, dict | None]:
    actual = {"superficie_ha": str(fila.superficie_ha) if fila.superficie_ha is not None else None, "vertices": vertices_de(fila.wkt)} if fila.wkt else None
    propuesto = (fila.validacion_superficie or {}).get("poligono_solicitante")
    if propuesto:
        return propuesto, actual
    return actual, None


def _conservar_poligono_solicitante(fila: Solicitud) -> None:
    registro = dict(fila.validacion_superficie or {})
    if registro.get("poligono_solicitante") or not fila.wkt:
        return
    registro["poligono_solicitante"] = {
        "superficie_ha": str(fila.superficie_ha) if fila.superficie_ha is not None else None,
        "vertices": vertices_de(fila.wkt),
    }
    fila.validacion_superficie = registro


def serializar(fila: Solicitud, quien: dict | None = None) -> dict:
    personal = bool(quien and quien.get("clase") == "personal")
    poligono_solicitante, poligono_visita = _par_poligonos(fila)
    return {
        "id": fila.id,
        "cuenta_id": fila.cuenta_id,
        "convocatoria_id": fila.convocatoria_id,
        "programa": fila.programa,
        "tipo": fila.tipo,
        "etiqueta": fila.etiqueta,
        "grupo": fila.grupo,
        "documentacion_en_probosque": fila.documentacion_en_probosque,
        "declaratoria_sin_litigio": fila.declaratoria_sin_litigio,
        "aviso_privacidad": fila.aviso_privacidad,
        "nombre_predio": fila.nombre_predio,
        "localidad": fila.localidad,
        "programa_manejo": fila.programa_manejo,
        "tiene_certificado": fila.tiene_certificado,
        "tipo_certificado": fila.tipo_certificado,
        "datos_tecnicos": fila.datos_tecnicos or {},
        "validacion_superficie": resumen_superficie(fila),
        "dictamen_superficie": (fila.validacion_superficie or {}).get("dictamen_superficie"),
        "dictamen_juridico": fila.dictamen_juridico,
        "dictamen_tecnico": fila.dictamen_tecnico,
        "resolucion": _resolucion(fila),
        "contrato": _contrato(fila),
        "entregas": _entregas(fila),
        "verificacion": _verificacion(fila),
        "informe": _informe(fila),
        "periodo": _periodo(fila),
        "pide_clabe": pide_clabe(fila),
        "anexos": _anexos(fila),
        "cierre": _cierre(fila),
        "quejas": _quejas(fila),
        "revision_delegacion": (fila.revision_delegacion or []) if quien and quien.get('clase') == 'personal' else publico(fila.revision_delegacion, fila.correccion or ''),
        "revision_juridica": (fila.revision_juridica or []) if quien and quien.get('clase') == 'personal' else [],
        "cita_visita": fila.cita_visita,
        "informe_visita": fila.informe_visita if quien and quien.get("clase") == "personal" else None,
        "minuta_visita": next(({"id": archivo.id, "nombre": archivo.nombre, "titulo": archivo.titulo} for archivo in fila.documentos if archivo.clase == "minuta_visita"), None) if personal else None,
        "diagnostico_visita": [{"id": archivo.id, "nombre": archivo.nombre, "titulo": archivo.titulo} for archivo in fila.documentos if archivo.clase in {"evidencia_visita", "informe_visita_diagnostico"}] if personal else [],
        "poligono_solicitante": poligono_solicitante,
        "poligono_visita": poligono_visita,
        "comunicaciones_subsanacion": comunicaciones(fila.revision_delegacion, fila.correccion or ''),
        "municipio": fila.municipio,
        "delegacion": fila.delegacion,
        "refrendos": [{"anio": item.anio, "folio": item.folio} for item in fila.refrendos],
        "estado": fila.estado,
        "folio": fila.folio,
        "prefolio": fila.prefolio,
        "entregado_en": fila.entregado_en.isoformat() if fila.entregado_en else None,
        "momento": texto_fecha(fila.entregado_en or fila.modificado_en or fila.creado_en),
        "quien_recibio": fila.quien_recibio,
        "fecha_recepcion": fila.fecha_recepcion.isoformat() if fila.fecha_recepcion else None,
        "observaciones": fila.observaciones,
        "lugar_visita": fila.lugar_visita,
        "fecha_visita": fila.fecha_visita.isoformat() if fila.fecha_visita else None,
        "correccion": fila.correccion,
        "fecha_limite_subsanacion": fila.fecha_limite_subsanacion.isoformat() if fila.fecha_limite_subsanacion else None,
        "superficie_ha": fila.superficie_ha,
        "tiene_poligono": bool(fila.wkt),
        "vertices": vertices_de(fila.wkt),
        "creado_en": fila.creado_en.isoformat() if fila.creado_en else None,
        "modificado_en": fila.modificado_en.isoformat() if fila.modificado_en else None,
        "modificado_por": fila.modificado_por,
        "personas": [
            {
                "id": persona.id,
                "papel": persona.papel,
                "nombre": persona.nombre,
                "tipo_identificacion": persona.tipo_identificacion,
                "sin_domicilio": persona.sin_domicilio,
                **{campo: getattr(persona, campo) for campo in CAMPOS_PERSONA},
                "fecha_nacimiento": persona.fecha_nacimiento.isoformat() if persona.fecha_nacimiento else None,
            }
            for persona in fila.personas if not persona.papel.startswith("anterior_")
        ],
        "firma_codigo": fila.firma_codigo or "",
        "formatos": [
            {"id": archivo.id, "nombre": archivo.nombre, "titulo": archivo.titulo or titulo_de(archivo, {persona.id: persona for persona in fila.personas})}
            for archivo in fila.documentos if archivo.clase in CLASES_LLENADO
        ],
        "fo_pb_501_preliminar": next(({"id": archivo.id, "nombre": archivo.nombre} for archivo in fila.documentos if archivo.clase == "fo_pb_501_preliminar"), None),
        "archivos": [
            {
                "id": archivo.id,
                "clase": archivo.clase,
                "nombre": archivo.nombre,
                "titulo": archivo.titulo or titulo_de(archivo, {persona.id: persona for persona in fila.personas}),
                "persona_id": archivo.persona_id,
            }
            for archivo in fila.documentos if archivo.clase not in {"fo_pb_501_preliminar", "comprobante_visita", "informe_visita_diagnostico", "informe_visita_acta", "minuta_visita", *CLASES_LLENADO, "acuerdo_comite", "contrato", "evidencia_compromiso", "comprobante_entrega", "oficio_pago", *CLASES_VERIFICACION, *CLASES_INFORME, *CLASES_PERIODO, *CLASES_CIERRE, *CLASES_ANEXO} and not (archivo.clase == 'evidencia_visita' and quien and quien.get('clase') == 'solicitante')
        ],
    }


ESTADOS_LISTA = {"recibida", "dictaminada_juridico", "dictaminada_tecnico", "resuelta", "formalizada", "seguimiento", "cerrada", "archivada"}


def dictamenes_listos(fila: Solicitud) -> bool:
    juridico = (fila.dictamen_juridico or "").strip()
    tecnico = (fila.dictamen_tecnico or "").strip()
    if juridico == "no_procedente":
        return True
    return juridico == "procedente" and tecnico in {"factible", "no_factible"}


def exige_lista(quien: dict) -> None:
    if quien.get("clase") != "personal" or quien.get("puesto") not in {"area_tecnica", "comite"}:
        raise HTTPException(status_code=403, detail="Esta lista es del área técnica y del comité")


class SuperficieAsignadaEntrada(BaseModel):
    superficie: str | None = None


def puede_ver(fila: Solicitud, quien: dict) -> bool:
    if quien["clase"] == "solicitante":
        return fila.cuenta_id == quien["id"]
    if quien["puesto"] == "delegacion":
        return fila.delegacion == quien["delegacion"] and fila.estado in {"enviada", "subsanacion", "recibida"}
    if quien["puesto"] == "unidad_juridica":
        return fila.estado in {"recibida", "dictaminada_juridico"}
    if quien["puesto"] == "area_tecnica":
        return fila.estado in {"recibida", "dictaminada_juridico", "dictaminada_tecnico"}
    if quien["puesto"] == "coordinacion_delegaciones":
        return fila.estado in {"enviada", "subsanacion", "recibida", "dictaminada_juridico", "dictaminada_tecnico", "resuelta", "formalizada", "seguimiento", "cerrada", "archivada"}
    if quien["puesto"] == "comite" and quien["clase"] == "personal":
        return fila.estado in {"recibida", "dictaminada_juridico", "dictaminada_tecnico", "resuelta", "formalizada", "seguimiento", "cerrada", "archivada"}
    if quien["puesto"] == "administracion_finanzas":
        if fila.estado == "formalizada":
            return True
        return fila.estado == "resuelta" and fila.resolucion is not None and fila.resolucion.resultado == "aprobada"
    if quien["puesto"] == "seguimiento":
        return fila.estado in {"formalizada", "seguimiento", "cerrada", "archivada"}
    if quien["puesto"] in CONSULTA:
        return True if quien["puesto"] == "super_admin" else fila.estado in {"enviada", "subsanacion", "recibida", "dictaminada_juridico", "dictaminada_tecnico", "resuelta", "formalizada"}
    return False


def exigir_vista(fila: Solicitud | None, quien: dict) -> Solicitud:
    if fila is None or not puede_ver(fila, quien):
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    return fila


def exigir_borrador(fila: Solicitud, quien: dict) -> None:
    exige(quien, {"solicitante"})
    if fila.cuenta_id != quien["id"] or fila.estado not in {"borrador", "subsanacion"}:
        raise HTTPException(status_code=409, detail="Esta solicitud ya no se puede modificar")


def _contrato(fila: Solicitud) -> dict | None:
    contrato = fila.contrato
    if contrato is None:
        return None
    return {
        "formalizado": contrato.formalizado,
        "documento_id": contrato.documento_id,
        "clabe": contrato.clabe or "",
        "compromisos": [
            {"id": item.id, "texto": item.texto, "marcado": item.marcado, "documento_id": item.documento_id}
            for item in sorted(contrato.compromisos, key=lambda item: item.orden)
        ],
    }


VERIFICACION: dict[str, tuple] = {}
CLASES_VERIFICACION: set[str] = set()
INFORME = {
    "CC": (("fo_pb_509_a", "informe_509", "FO-PB-509-A"),),
    "PSA": (
        ("informe", "informe_actividades", "Informe final de actividades"),
        ("facturas", "informe_facturas", "Comprobación de gastos del 60 %"),
        ("listas_raya", "informe_listas", "Listas de raya"),
        ("fotografias", "informe_fotografias", "Fotografías del avance"),
    ),
    "MFS": (("entregable", "entregable_manejo", "Bitácora para la autorización, o la autorización. En certificación, la solicitud de auditoría o el plan de auditoría"),),
}
CLASES_INFORME = {clase for piezas in INFORME.values() for _, clase, _ in piezas}
CIERRE_DELEGACION = {
    "RHF": (("formato", "formato_conclusion", "Formato de verificación de conclusión"),),
    "PS": (("verificacion", "verificacion_campo", "Documento de verificación en campo"),),
}
CLASE_MINUTA = "minuta_seguimiento"
CLASES_PERIODO = {
    CLASE_MINUTA, "formato_conclusion", "verificacion_campo", "entregable_manejo",
    "informe_actividades", "informe_509", "informe_facturas", "informe_listas", "informe_fotografias",
    "informe_final", "bitacora_auditoria", "verificacion_510", "acta_511", "minuta_verificacion",
}
PROGRAMAS_AVISO = {"CC", "RHF", "PS"}
PROGRAMAS_MARCA_VISITA = {"CC", "PSA"}
CIERRE_ARCHIVOS = (
    ("pagos", "expediente_pagos", "Expediente de pagos"),
    ("predio", "expediente_predio", "Expediente del predio"),
    ("administrativo", "expediente_administrativo", "Expediente administrativo"),
)
CLASES_CIERRE = {clase for _, clase, _ in CIERRE_ARCHIVOS}
METAS = {
    "CC": ("metas", "metas_520_b", "FO-PB-520-B. Propuesta de actividades que permitan mantener o incrementar los almacenes de carbono"),
    "PSA": ("metas", "metas_520_a", "FO-PB-520 A"),
    "PS": ("metas", "metas_compromisos", "Compromisos"),
    "MFS": ("metas", "contrato_asesor", "Contrato con el asesor o la certificadora"),
}
NUCLEO_ARCHIVOS = (
    ("cuenta", "cuenta_mancomunada", "Cuenta mancomunada"),
    ("anexo", "anexo_tecnico", "Anexo técnico"),
)
CLASES_ANEXO = {clase for _, clase, _ in (*METAS.values(), *NUCLEO_ARCHIVOS)}
CAMPOS_DINERO_PS = (
    "superficie_total", "comercial", "maderable", "navideno", "agave", "celulosico",
    "dendroenergeticos", "follaje", "biocombustible", "agroforestal", "otros",
    "mantenimiento_2023", "mantenimiento_2024", "mantenimiento_2025",
)


def _medida(valor) -> float:
    texto = str(valor or "").strip().replace(",", "")
    if not texto:
        return 0
    try:
        return float(texto)
    except ValueError:
        return 0


def es_navidad(fila: Solicitud) -> bool:
    if fila.programa != "PS":
        return False
    datos = fila.datos_tecnicos or {}
    navidad = _medida(datos.get("superficie_navidad")) > 0 or bool(str(datos.get("anio_establecimiento") or "").strip())
    return navidad and all(_medida(datos.get(clave)) <= 0 for clave in CAMPOS_DINERO_PS)


def pide_clabe(fila: Solicitud) -> bool:
    return fila.programa != "PSA" and not es_navidad(fila)


def piezas_anexo(fila: Solicitud) -> tuple[tuple[str, str, str], ...]:
    piezas = []
    if fila.programa in METAS:
        piezas.append(METAS[fila.programa])
    if fila.tipo == "nucleo_agrario":
        piezas.extend(NUCLEO_ARCHIVOS)
    return tuple(piezas)


def _anexos(fila: Solicitud) -> list[dict]:
    por_clase = {documento.clase: documento for documento in fila.documentos if documento.clase in CLASES_ANEXO}
    return [
        {"clave": clave, "titulo": titulo, "documento_id": por_clase[clase].id if clase in por_clase else None}
        for clave, clase, titulo in piezas_anexo(fila)
    ]


def _verificacion(fila: Solicitud) -> list[dict]:
    piezas = VERIFICACION.get(fila.programa, ())
    por_clase = {documento.clase: documento for documento in fila.documentos if documento.clase in CLASES_VERIFICACION}
    return [
        {"clave": clave, "titulo": titulo, "documento_id": por_clase[clase].id if clase in por_clase else None}
        for clave, clase, titulo in piezas
    ]


def en_periodo(fila: Solicitud) -> bool:
    if fila.resolucion is None or fila.resolucion.resultado != "aprobada":
        return False
    if fila.estado not in {"resuelta", "formalizada", "seguimiento", "cerrada", "archivada"}:
        return False
    if fila.contrato is not None and fila.contrato.documento_id:
        return True
    return any(documento.clase in {"contrato_adhesion", "contrato"} for documento in fila.documentos)


def paquete_listo(fila: Solicitud) -> bool:
    if any(visita.resultado == "incumplimiento" for visita in fila.visitas):
        return False
    clases = {documento.clase for documento in fila.documentos}
    hay_cierre = any(visita.cierre for visita in fila.visitas)
    if fila.programa == "CC":
        return "informe_509" in clases or hay_cierre
    if fila.programa == "PSA":
        necesarias = {"informe_actividades", "informe_facturas", "informe_listas", "informe_fotografias"}
        return hay_cierre and necesarias <= clases
    if fila.programa == "RHF":
        return "formato_conclusion" in clases
    if fila.programa == "PS":
        return "verificacion_campo" in clases
    if fila.programa == "MFS":
        return bool(clases & {"entregable_manejo", "bitacora_auditoria", "informe_final"})
    return False


def _periodo(fila: Solicitud) -> dict:
    piezas_persona = INFORME.get(fila.programa, ())
    piezas_delegacion = CIERRE_DELEGACION.get(fila.programa, ())
    por_clase = {documento.clase: documento for documento in fila.documentos}
    visitas = sorted(fila.visitas, key=lambda visita: (visita.fecha, visita.id))
    return {
        "abierto": en_periodo(fila),
        "aviso": fila.aviso_termino.isoformat() if fila.aviso_termino else "",
        "pide_aviso": fila.programa in PROGRAMAS_AVISO,
        "marca_visita": fila.programa in PROGRAMAS_MARCA_VISITA,
        "navidad": es_navidad(fila),
        "visitas": [
            {"id": visita.id, "fecha": visita.fecha.isoformat(), "documento_id": visita.documento_id, "cierre": visita.cierre, "resultado": visita.resultado or "", "superficie_acreditada": visita.superficie_acreditada, "medicion": visita.medicion or {}}
            for visita in visitas
        ],
        "archivos_persona": [
            {"clave": clave, "titulo": titulo, "documento_id": por_clase[clase].id if clase in por_clase else None}
            for clave, clase, titulo in piezas_persona
        ],
        "archivos_delegacion": [
            {"clave": clave, "titulo": titulo, "documento_id": por_clase[clase].id if clase in por_clase else None}
            for clave, clase, titulo in piezas_delegacion
        ],
        "paquete": paquete_listo(fila),
        "marca": fila.informe_marca or "",
        "reintegro": _dato_reintegro(fila),
    }


def _dato_reintegro(fila: Solicitud) -> dict | None:
    caso = fila.reintegro
    if caso is None:
        return None
    from app.reintegro import pieza
    return pieza(caso, fila)


def _informe(fila: Solicitud) -> dict:
    piezas = INFORME.get(fila.programa, ())
    por_clase = {documento.clase: documento for documento in fila.documentos if documento.clase in CLASES_INFORME}
    return {
        "marca": fila.informe_marca or "",
        "correccion": fila.informe_correccion or "",
        "archivos": [
            {"clave": clave, "titulo": titulo, "documento_id": por_clase[clase].id if clase in por_clase else None}
            for clave, clase, titulo in piezas
        ],
    }


def texto_cierre(fila: Solicitud) -> str:
    if fila.cierre_tipo == "cierre":
        return "El apoyo quedó en cierre."
    if fila.cierre_tipo == "terminacion":
        return "El apoyo quedó en terminación."
    if fila.cierre_tipo == "reintegro":
        return "El apoyo quedó en reintegro. El depósito de lo ya ministrado ya está registrado."
    return ""


def _cierre(fila: Solicitud) -> dict:
    por_clase = {documento.clase: documento for documento in fila.documentos if documento.clase in CLASES_CIERRE}
    return {
        "tipo": fila.cierre_tipo or "",
        "texto": texto_cierre(fila),
        "archivos": [
            {"clave": clave, "titulo": titulo, "documento_id": por_clase[clase].id if clase in por_clase else None}
            for clave, clase, titulo in CIERRE_ARCHIVOS
        ],
    }


def _quejas(fila: Solicitud) -> list[dict]:
    return [
        {"id": queja.id, "texto": queja.texto, "respuesta": queja.respuesta or ""}
        for queja in sorted(fila.quejas, key=lambda item: item.id)
    ]


def _entregas(fila: Solicitud) -> list[dict]:
    return [
        {
            "id": item.id,
            "fecha": item.fecha.isoformat(),
            "tipo": item.tipo,
            "monto": item.monto,
            "documento_id": item.documento_id,
            "confirmada": item.confirmada,
        }
        for item in sorted(fila.entregas, key=lambda item: (item.fecha, item.id))
    ]


def _resolucion(fila: Solicitud) -> dict | None:
    acuerdo = fila.resolucion
    if acuerdo is None:
        return None
    return {
        "resultado": acuerdo.resultado,
        "sesion": acuerdo.sesion,
        "acuerdo": acuerdo.acuerdo,
        "fecha_resolucion": acuerdo.fecha_resolucion.isoformat(),
        "motivo": acuerdo.motivo,
        "observaciones": acuerdo.observaciones,
        "documento_id": acuerdo.documento_id,
        "usuario_id": acuerdo.usuario_id,
        "creado_en": acuerdo.creado_en.isoformat() if acuerdo.creado_en else None,
    }


def marcar(fila: Solicitud, quien: dict) -> None:
    fila.modificado_en = datetime.utcnow()
    fila.modificado_por = quien["id"] or None


def _marcar_enviada(db: Session, fila: Solicitud, quien: dict) -> None:
    ya_recibida = bool(fila.folio and fila.fecha_recepcion)
    fila.correccion = ""
    fila.fecha_limite_subsanacion = None
    fila.estado = "recibida" if ya_recibida else "enviada"
    marcar(fila, quien)
    if not ya_recibida:
        asignar_prefolio(fila, fila.modificado_en or datetime.utcnow())
    escribir_acuse(db, fila)
    escribir_formatos(db, fila)
    db.flush()
    db.expire(fila, ["documentos"])
    uniformar_nombres(fila)


def exigir_enviada(fila: Solicitud, quien: dict) -> None:
    exige(quien, {"delegacion"})
    if fila.delegacion != quien["delegacion"] or fila.estado != "enviada":
        raise HTTPException(
            status_code=409,
            detail="Solo se recibe o se pide corrección si la solicitud está enviada y es de esa delegación",
        )




def preparar_fila(db: Session, fila: Solicitud) -> bool:
    cambio = completar_acuse(db, fila)
    if fila.folio and fila.fecha_recepcion and fila.estado not in {"borrador", "enviada", "subsanacion"}:
        if cambio:
            db.flush()
            db.expire(fila, ["documentos"])
        if not any(documento.clase == "acuse_recepcion" for documento in fila.documentos):
            escribir_acuse_recepcion(db, fila)
            cambio = True
    if cambio:
        db.flush()
        db.expire(fila, ["documentos"])
    if uniformar_nombres(fila):
        cambio = True
    return cambio


CLASES_JURIDICAS = {
    "fo_pb_501_llenado", "fo_pb_502_llenado",
    "identificacion", "curp", "comprobante", "tenencia",
    "carta_poder", "acta_eleccion", "acta_predio", "acta_constitutiva",
}


def _ids_juridicos(fila: Solicitud) -> set[int]:
    return {documento.id for documento in fila.documentos if documento.clase in CLASES_JURIDICAS}


def _revision(fila: Solicitud, marcas: list[MarcaDocumento], mensaje_incorrecto: str = "", omitir: set[str] | None = None, solo_juridico: bool = False) -> list[dict]:
    if solo_juridico:
        return _revision_juridica(fila, marcas, mensaje_incorrecto)
    predios = [marca for marca in marcas if marca.archivo_id == 0]
    documentos = [marca for marca in marcas if marca.archivo_id != 0]
    if len(predios) != 1:
        raise HTTPException(status_code=422, detail="Falta marcar el predio")
    predio = predios[0]
    nota_predio = predio.nota.strip()
    if not predio.correcto and not nota_predio:
        raise HTTPException(status_code=422, detail="Escribe las observaciones del predio")
    if mensaje_incorrecto and not predio.correcto:
        raise HTTPException(status_code=422, detail=mensaje_incorrecto)
    guardadas = [
        {
            "archivo_id": 0,
            "correcto": predio.correcto,
            "nota": nota_predio,
            "nota_subsanacion": predio.nota_subsanacion.strip(),
            "titulo": "Predio",
        }
    ]
    if not fila.documentos:
        if documentos:
            raise HTTPException(status_code=422, detail="Falta marcar cada documento")
        return guardadas
    fuera = {"fo_pb_501_preliminar", "evidencia_visita", "informe_visita_diagnostico", "informe_visita_acta", "minuta_visita", "comprobante_visita", "acuse", "acuse_recepcion", *CLASES_LLENADO, *(omitir or set())}
    ids = {documento.id for documento in fila.documentos if documento.clase not in fuera}
    if len(documentos) != len(ids) or {marca.archivo_id for marca in documentos} != ids:
        raise HTTPException(status_code=422, detail="Falta marcar cada documento")
    personas = {persona.id: persona for persona in fila.personas}
    for marca in documentos:
        nota = marca.nota.strip()
        if not marca.correcto and not nota:
            raise HTTPException(status_code=422, detail="Escribe las observaciones del documento")
        if mensaje_incorrecto and not marca.correcto:
            raise HTTPException(status_code=422, detail=mensaje_incorrecto)
        documento = next(item for item in fila.documentos if item.id == marca.archivo_id)
        guardadas.append(
            {
                "archivo_id": marca.archivo_id,
                "correcto": marca.correcto,
                "nota": nota,
                "nota_subsanacion": marca.nota_subsanacion.strip(),
                "titulo": documento.titulo or titulo_de(documento, personas),
            }
        )
    return guardadas


def _revision_juridica(fila: Solicitud, marcas: list[MarcaDocumento], mensaje_incorrecto: str) -> list[dict]:
    documentos = [marca for marca in marcas if marca.archivo_id > 0]
    ids = _ids_juridicos(fila)
    if {marca.archivo_id for marca in documentos} != ids:
        raise HTTPException(status_code=422, detail="Falta marcar la documentación legal")
    personas = {persona.id: persona for persona in fila.personas}
    guardadas = []
    for marca in documentos:
        nota = marca.nota.strip()
        if not marca.correcto and not nota:
            raise HTTPException(status_code=422, detail="Escribe las observaciones del documento")
        if mensaje_incorrecto and not marca.correcto:
            raise HTTPException(status_code=422, detail=mensaje_incorrecto)
        documento = next(item for item in fila.documentos if item.id == marca.archivo_id)
        if documento.clase not in CLASES_JURIDICAS:
            raise HTTPException(status_code=422, detail="Ese documento no forma parte del dictamen jurídico")
        guardadas.append({
            "archivo_id": marca.archivo_id,
            "correcto": marca.correcto,
            "nota": nota,
            "nota_subsanacion": marca.nota_subsanacion.strip(),
            "titulo": documento.titulo or titulo_de(documento, personas),
        })
    return guardadas


def _comprobar_versiones(actual, marcas):
    borradores = {x.get('archivo_id'): x.get('borrador') or {} for x in (actual or [])}
    if any(marca.version != borradores.get(marca.archivo_id, {}).get('version', 0) for marca in marcas):
        raise HTTPException(status_code=409, detail='La revisión cambió; recarga antes de finalizar')


@router.put('/solicitudes/{solicitud_id}/revision-documental/borrador')
def revision_borrador(solicitud_id: int, cuerpo: BorradorRevision, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {'delegacion', 'unidad_juridica'})
    if not quien['id']:
        raise HTTPException(status_code=403, detail='Falta la identidad del responsable')
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = exigir_vista(carga(db, solicitud_id), quien)
    area = quien['puesto']
    if area == 'delegacion':
        exigir_enviada(fila, quien)
        campo = 'revision_delegacion'
        omitir = {'acuse'}
    else:
        if fila.estado != 'recibida':
            raise HTTPException(status_code=409, detail='Solo se revisa una solicitud recibida')
        campo = 'revision_juridica'
        omitir = None
    ids = _ids_juridicos(fila) if omitir is None else {0} | {d.id for d in fila.documentos if d.clase not in {'fo_pb_501_preliminar', 'evidencia_visita', 'informe_visita_diagnostico', 'informe_visita_acta', 'minuta_visita', 'comprobante_visita', 'acuse', 'acuse_recepcion', *CLASES_LLENADO, *omitir}}
    setattr(fila, campo, guardar_borradores(getattr(fila, campo), cuerpo.documentos, area, quien['id'], ids))
    db.commit()
    return serializar(carga(db, solicitud_id), quien)


def _texto_correccion(general: str, marcas: list[dict]) -> str:
    lineas = [general.strip()] if general.strip() else []
    lineas.extend(f"{marca['titulo']}: {marca['nota_subsanacion']}" for marca in marcas if not marca["correcto"] and marca.get('nota_subsanacion'))
    return "\n".join(lineas).strip()


def siguiente_folio(db: Session, fila: Solicitud) -> str:
    programa = (fila.programa or "PROG").upper()
    encontrado = re.search(r"(20\d{2})", fila.prefolio or "")
    anio = encontrado.group(1) if encontrado else "2026"
    prefijo = f"{programa}-{anio}-"
    usados = db.scalars(select(Solicitud.folio).where(Solicitud.folio.like(f"{prefijo}%"))).all()
    mayor = 0
    for folio in usados:
        coincidencia = re.fullmatch(rf"{re.escape(prefijo)}(\d+)", folio or "")
        if coincidencia:
            mayor = max(mayor, int(coincidencia.group(1)))
    numero = mayor + 1
    while db.scalar(select(Solicitud.id).where(Solicitud.folio == f"{prefijo}{numero:04d}")) is not None:
        numero += 1
    return f"{prefijo}{numero:04d}"


def guardar_pdf(solicitud_id: int, archivo: UploadFile) -> tuple[str, str]:
    nombre = archivo.filename or "archivo.pdf"
    if not nombre.lower().endswith(".pdf"):
        raise HTTPException(status_code=422, detail="El archivo tiene que ser PDF")
    contenido = archivo.file.read()
    if not contenido:
        raise HTTPException(status_code=422, detail="El archivo está vacío")
    if len(contenido) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="El archivo pasa de 20 MB")
    relativo = f"{uuid4().hex}.pdf"
    (carpeta_solicitud(solicitud_id) / relativo).write_bytes(contenido)
    return relativo, nombre


@router.get("/solicitudes")
def listar(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    filas = db.scalars(
        select(Solicitud)
        .options(selectinload(Solicitud.personas), selectinload(Solicitud.documentos), selectinload(Solicitud.refrendos), selectinload(Solicitud.resolucion), selectinload(Solicitud.contrato).selectinload(ContratoExpediente.compromisos), selectinload(Solicitud.entregas), selectinload(Solicitud.quejas))
        .order_by(Solicitud.id.desc())
    ).all()
    visibles = [fila for fila in filas if puede_ver(fila, quien)]
    if any(preparar_fila(db, fila) for fila in visibles):
        db.commit()
        visibles = [carga(db, fila.id) for fila in visibles]
    return [serializar(fila, quien) for fila in visibles if fila]


@router.get("/listas/solicitudes")
def listar_listas(db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_lista(quien)
    filas = db.scalars(
        select(Solicitud)
        .options(selectinload(Solicitud.personas), selectinload(Solicitud.documentos), selectinload(Solicitud.refrendos), selectinload(Solicitud.resolucion), selectinload(Solicitud.contrato).selectinload(ContratoExpediente.compromisos), selectinload(Solicitud.entregas), selectinload(Solicitud.quejas))
        .order_by(Solicitud.id.desc())
    ).all()
    return [serializar(fila, quien) for fila in filas if fila.estado in ESTADOS_LISTA and dictamenes_listos(fila)]


@router.put("/listas/solicitudes/{solicitud_id}/superficie")
def asignar_superficie(solicitud_id: int, cuerpo: SuperficieAsignadaEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige_lista(quien)
    fila = carga(db, solicitud_id)
    if fila is None or fila.estado not in ESTADOS_LISTA or not dictamenes_listos(fila):
        raise HTTPException(status_code=404, detail="La solicitud no está en la lista del ejercicio")
    registro = dict(fila.validacion_superficie or {})
    actual = dict(registro.get("dictamen_superficie") or {})
    texto = (cuerpo.superficie or "").strip()
    if not texto:
        actual["superficie_asignada"] = None
    else:
        numero = numero_superficie(texto.replace(",", "."))
        if numero is None:
            raise HTTPException(status_code=422, detail="La superficie asignada no es un número")
        tope = numero_superficie(actual.get("superficie_factible"))
        if tope is None and fila.superficie_ha is not None:
            tope = numero_superficie(fila.superficie_ha)
        if tope is not None and numero > tope:
            raise HTTPException(status_code=422, detail="La superficie asignada no puede subir del dictamen")
        actual["superficie_asignada"] = str(numero)
    registro["dictamen_superficie"] = actual
    fila.validacion_superficie = registro
    marcar(fila, quien)
    db.commit()
    return serializar(carga(db, fila.id), quien)


@router.post("/solicitudes/requisitos-documentales")
def consultar_requisitos(cuerpo: ConsultaRequisitosEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"solicitante"})
    archivos = []
    personas = cuerpo.solicitud.get("personas") or []
    if cuerpo.solicitud_id:
        fila = exigir_vista(carga(db, cuerpo.solicitud_id), quien)
        exigir_borrador(fila, quien)
        archivos = fila.documentos
        anteriores = {p.papel: p for p in fila.personas}
        personas = [{**p, "id": anteriores[p["papel"]].id if p.get("papel") in anteriores
                     and not _identidad_cambiada(anteriores[p["papel"]], p) else None}
                    for p in personas if isinstance(p, dict)]
    return requisitos_documentales(cuerpo.solicitud, personas, archivos, cuerpo.documentos)


@router.post("/solicitudes")
def crear(cuerpo: SolicitudEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {"solicitante"})
    if cuerpo.tipo not in TIPOS:
        raise HTTPException(status_code=422, detail="El tipo de solicitante no existe")
    if cuerpo.delegacion not in DELEGACIONES:
        raise HTTPException(status_code=422, detail="La delegación tiene que ser una de las nueve")
    _validar_catalogos(cuerpo)
    fila = Solicitud(
        cuenta_id=quien["id"],
        convocatoria_id=cuerpo.convocatoria_id,
        programa=cuerpo.programa,
        nombre_solicitante=_nombre_titular(cuerpo.personas),
        municipio=cuerpo.municipio.strip(),
        delegacion=cuerpo.delegacion,
        tipo=cuerpo.tipo,
        modificado_por=quien["id"],
        modificado_en=datetime.utcnow(),
    )
    _copiar_solicitud(fila, cuerpo)
    db.add(fila)
    db.flush()
    _guardar_personas(db, fila, cuerpo.personas)
    _guardar_refrendos(db, fila, cuerpo.refrendos)
    db.commit()
    return serializar(carga(db, fila.id), quien)


def _grupos_validos(valor: str, exigir: bool) -> bool:
    partes = [parte for parte in valor.split(",") if parte]
    if not partes:
        return not exigir
    if "ninguno" in partes and len(partes) > 1:
        return False
    return all(parte in GRUPOS for parte in partes)


def _nombre_titular(personas: list[PersonaEntrada]) -> str:
    titular = next((persona for persona in personas if persona.papel == "titular" and persona.nombre.strip()), None)
    if titular is None:
        return "Borrador"
    return " ".join(parte for parte in (titular.primer_apellido, titular.segundo_apellido, titular.nombre) if parte.strip()) or "Borrador"


def _validar_catalogos(cuerpo: SolicitudEntrada) -> None:
    if cuerpo.etiqueta not in ETIQUETAS:
        raise HTTPException(status_code=422, detail="La etiqueta del formato no existe")
    if not _grupos_validos(cuerpo.grupo, exigir=False):
        raise HTTPException(status_code=422, detail="El grupo de quien solicita no existe")
    for refrendo in cuerpo.refrendos:
        if refrendo.anio not in ANIOS_REFRENDO:
            raise HTTPException(status_code=422, detail="El refrendo solo puede ser de 2023, 2024 o 2025")


CLAVES_TECNICAS = {
    "carta_poder_activa",
    "superficie_estatal", "anio_convenio", "superficie_conafor", "observaciones",
    "superficie_total", "modalidad_uno", "modalidad_dos", "bosques_agua",
    "preservacion_2023", "preservacion_2024", "preservacion_2025",
    "comercial", "maderable", "navideno", "agave", "celulosico", "dendroenergeticos",
    "follaje", "biocombustible", "agroforestal", "otros",
    "mantenimiento_2023", "mantenimiento_2024", "mantenimiento_2025",
    "anio_establecimiento", "superficie_navidad", "otro_programa", "otro_programa_donde",
    "reforestacion",
    "etf_maderable", "etf_no_maderable", "recursos_no_maderable",
    "etf_pmf", "recursos_pmf", "etf_uma", "recursos_uma", "etf_dtu",
    "etf_informe", "recursos_informe",
    "prestador_nombre", "registro_libro", "registro_tipo", "registro_volumen",
    "registro_numero", "registro_anio", "prestador_domicilio", "prestador_telefono", "prestador_correo",
    "fsc_grupal", "fsc_cadena", "fsc_mantenimiento_grupal", "fsc_mantenimiento_cadena", "fsc_ecosistemicos",
}
MARCAS_TECNICAS = {
    "etf_maderable", "etf_no_maderable", "etf_pmf", "etf_uma", "etf_dtu", "etf_informe",
    "fsc_grupal", "fsc_cadena", "fsc_mantenimiento_grupal", "fsc_mantenimiento_cadena", "fsc_ecosistemicos",
    "otro_programa",
}
DEPENDE_DE = {
    "recursos_no_maderable": "etf_no_maderable",
    "recursos_pmf": "etf_pmf",
    "recursos_uma": "etf_uma",
    "recursos_informe": "etf_informe",
    "otro_programa_donde": "otro_programa",
}


def _datos_tecnicos(datos: dict) -> dict[str, str]:
    limpio: dict[str, str] = {}
    for clave in CLAVES_TECNICAS:
        valor = datos.get(clave, "")
        if not isinstance(valor, str):
            continue
        valor = " ".join(valor.split())[:400]
        if clave in MARCAS_TECNICAS:
            valor = "si" if valor == "si" else ""
        if valor:
            limpio[clave] = valor
    for texto, marca in DEPENDE_DE.items():
        if limpio.get(marca) != "si":
            limpio.pop(texto, None)
    return limpio


def _copiar_solicitud(fila: Solicitud, cuerpo: SolicitudEntrada) -> None:
    fila.etiqueta = cuerpo.etiqueta
    fila.grupo = cuerpo.grupo
    fila.documentacion_en_probosque = cuerpo.documentacion_en_probosque
    fila.declaratoria_sin_litigio = cuerpo.declaratoria_sin_litigio
    fila.aviso_privacidad = cuerpo.aviso_privacidad
    fila.nombre_predio = cuerpo.nombre_predio.strip()
    fila.localidad = cuerpo.localidad.strip()
    fila.programa_manejo = cuerpo.programa_manejo
    fila.tiene_certificado = cuerpo.tiene_certificado
    fila.tipo_certificado = cuerpo.tipo_certificado.strip() if cuerpo.tiene_certificado else ""
    fila.datos_tecnicos = _datos_tecnicos(cuerpo.datos_tecnicos)


def _copiar_persona(destino: PersonaSolicitud, origen: PersonaEntrada) -> None:
    for campo in CAMPOS_PERSONA:
        valor = getattr(origen, campo)
        if isinstance(valor, str):
            valor = valor.strip()
        setattr(destino, campo, valor)


def _guardar_refrendos(db: Session, fila: Solicitud, refrendos: list[RefrendoEntrada]) -> None:
    actuales = {item.anio: item for item in fila.refrendos}
    vistos: set[int] = set()
    for refrendo in refrendos:
        folio = refrendo.folio.strip()
        if not folio:
            continue
        vistos.add(refrendo.anio)
        existente = actuales.get(refrendo.anio)
        if existente is None:
            db.add(Refrendo(solicitud_id=fila.id, anio=refrendo.anio, folio=folio))
        else:
            existente.folio = folio
    for anio, existente in actuales.items():
        if anio not in vistos:
            db.delete(existente)


def _identidad_cambiada(anterior, nueva) -> bool:
    def valor(obj, campo):
        return str((obj.get(campo) if isinstance(obj, dict) else getattr(obj, campo, "")) or "").strip().casefold()
    return any(valor(anterior, campo) != valor(nueva, campo) for campo in ("nombre", "primer_apellido", "segundo_apellido", "curp"))


def _guardar_personas(db: Session, fila: Solicitud, personas: list[PersonaEntrada]) -> None:
    actuales = {persona.papel: persona for persona in fila.personas}
    vistos: set[str] = set()
    for persona in personas:
        if persona.papel not in PAPELES:
            raise HTTPException(status_code=422, detail="El papel de la persona no existe")
        if persona.papel in vistos:
            raise HTTPException(status_code=422, detail="Ese papel ya está en la solicitud")
        nombre = persona.nombre.strip()
        if not nombre:
            continue
        vistos.add(persona.papel)
        if persona.tipo_identificacion and persona.tipo_identificacion not in IDENTIFICACIONES:
            raise HTTPException(status_code=422, detail="La identificación es INE, pasaporte u otra oficial con fotografía")
        if persona.estado_civil.strip() and persona.estado_civil.strip() not in ESTADOS_CIVILES:
            raise HTTPException(status_code=422, detail="El estado civil se elige de la lista")
        if persona.grado_estudios.strip() and persona.grado_estudios.strip() not in GRADOS_ESTUDIO:
            raise HTTPException(status_code=422, detail="El grado de estudios se elige de la lista")
        existente = actuales.get(persona.papel)
        if existente is not None and _identidad_cambiada(existente, persona) and any(d.persona_id == existente.id for d in fila.documentos):
            existente.papel = f"anterior_{existente.id}"
            existente = None
        if existente is None:
            existente = PersonaSolicitud(solicitud_id=fila.id, papel=persona.papel, nombre=nombre)
            db.add(existente)
        existente.nombre = nombre
        existente.tipo_identificacion = persona.tipo_identificacion
        existente.sin_domicilio = persona.sin_domicilio
        _copiar_persona(existente, persona)
    for papel, existente in actuales.items():
        if papel not in vistos and not any(d.persona_id == existente.id for d in fila.documentos):
            db.delete(existente)


@router.get("/solicitudes/{solicitud_id}")
def detalle(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    fila = exigir_vista(carga(db, solicitud_id), quien)
    if preparar_fila(db, fila):
        db.commit()
        fila = exigir_vista(carga(db, solicitud_id), quien)
    datos = serializar(fila, quien)
    if not fila.folio:
        datos["folio_propuesto"] = siguiente_folio(db, fila)
    return datos


@router.patch("/solicitudes/{solicitud_id}")
def cambiar(
    solicitud_id: int,
    cuerpo: SolicitudEntrada,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    fila = exigir_vista(carga(db, solicitud_id), quien)
    exigir_borrador(fila, quien)
    if cuerpo.tipo not in TIPOS:
        raise HTTPException(status_code=422, detail="El tipo de solicitante no existe")
    if cuerpo.delegacion not in DELEGACIONES:
        raise HTTPException(status_code=422, detail="La delegación tiene que ser una de las nueve")
    _validar_catalogos(cuerpo)
    fila.tipo = cuerpo.tipo
    fila.nombre_solicitante = _nombre_titular(cuerpo.personas)
    fila.municipio = cuerpo.municipio.strip()
    fila.delegacion = cuerpo.delegacion
    fila.programa = cuerpo.programa
    fila.convocatoria_id = cuerpo.convocatoria_id
    _copiar_solicitud(fila, cuerpo)
    _guardar_personas(db, fila, cuerpo.personas)
    _guardar_refrendos(db, fila, cuerpo.refrendos)
    marcar(fila, quien)
    db.commit()
    return serializar(carga(db, fila.id), quien)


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
    fila = exigir_vista(carga(db, solicitud_id), quien)
    exigir_borrador(fila, quien)
    if clase not in {
        "identificacion",
        "curp",
        "comprobante",
        "acta_constitutiva",
        "acta_eleccion",
        "acta_predio",
        "carta_poder",
        "tenencia",
        "fo_pb_502",
        "registro_plantacion",
        "proyecto_tecnico",
        "constancia_plantacion",
        "oficio_autorizacion",
        "autorizacion_centro",
        "carta_abastecimiento",
        "croquis_industria",
        "certificado_fsc",
        "certificado_manejo",
        "pedido",
    }:
        raise HTTPException(status_code=422, detail="Ese documento no forma parte de la solicitud")
    if persona_id and persona_id not in {persona.id for persona in fila.personas}:
        raise HTTPException(status_code=422, detail="La persona no está en la solicitud")
    ruta, original = guardar_pdf(fila.id, archivo)
    db.add(
        DocumentoSolicitud(
            solicitud_id=fila.id,
            clase=clase,
            nombre=(nombre or original).strip(),
            persona_id=persona_id or None,
            subido_por=quien["id"],
            ruta=ruta,
        )
    )
    marcar(fila, quien)
    db.commit()
    return serializar(carga(db, fila.id), quien)


def _baja_cierre(fila: Solicitud, archivo: DocumentoSolicitud, quien: dict) -> bool:
    return bool(fila.cierre_tipo) and archivo.clase in CLASES_CIERRE and quien["puesto"] in {"gestion_documental", "uippe"}


CLASES_ADHESION = {"contrato_adhesion", "metas_520_b", "metas_520_a", "contrato_asesor", "documento_bancario"}


def _baja_contrato_entrega(fila: Solicitud, archivo: DocumentoSolicitud, quien: dict) -> bool:
    if archivo.clase not in {"contrato_adhesion", "contrato"}:
        return False
    en_expediente = fila.estado in {"resuelta", "formalizada"} and fila.resolucion is not None and fila.resolucion.resultado == "aprobada"
    if not en_expediente and not (fila.contrato is not None and fila.contrato.formalizado):
        return False
    puesto = quien.get("puesto")
    if puesto == "fiduciaria":
        return fila.programa == "PSA"
    if puesto == "administracion_finanzas":
        return fila.programa != "PSA" and not es_navidad(fila)
    return False


def _baja_seguimiento(fila: Solicitud, archivo: DocumentoSolicitud, quien: dict) -> bool:
    if archivo.clase not in CLASES_PERIODO or not en_periodo(fila):
        return False
    puesto = quien.get("puesto")
    if puesto == "seguimiento":
        return True
    if puesto == "delegacion":
        return fila.delegacion == quien.get("delegacion")
    return False


def _baja_pedido(fila: Solicitud, archivo: DocumentoSolicitud, quien: dict) -> bool:
    if quien.get("clase") != "personal" or archivo.clase not in {"oficio_pago", "comprobante_entrega", "contrato_adhesion", "contrato", "identificacion", "dictamen_tecnico"}:
        return False
    tiene_contrato = any(documento.clase == "contrato_adhesion" for documento in fila.documentos) or (fila.contrato is not None and fila.contrato.formalizado)
    aprobada = fila.resolucion is not None and fila.resolucion.resultado == "aprobada" and fila.estado in {"resuelta", "formalizada", "seguimiento", "cerrada", "archivada"}
    if not tiene_contrato or not (aprobada or (fila.contrato is not None and fila.contrato.formalizado)):
        return False
    puesto = quien.get("puesto")
    if puesto == "delegacion":
        return fila.delegacion == quien.get("delegacion")
    if puesto == "area_tecnica":
        return True
    if puesto == "fiduciaria":
        return fila.programa == "PSA"
    if puesto == "administracion_finanzas":
        return fila.programa != "PSA" and not es_navidad(fila)
    return False


def _baja_adhesion(fila: Solicitud, archivo: DocumentoSolicitud, quien: dict) -> bool:
    resolucion = fila.resolucion
    return (
        quien.get("puesto") == "area_tecnica"
        and archivo.clase in CLASES_ADHESION
        and fila.estado == "resuelta"
        and resolucion is not None
        and resolucion.resultado == "aprobada"
    )


@router.get("/solicitudes/{solicitud_id}/archivos/{archivo_id}")
def bajar(solicitud_id: int, archivo_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    fila = carga(db, solicitud_id)
    if fila is None:
        raise HTTPException(status_code=404, detail="La solicitud no existe")
    archivo = next((item for item in fila.documentos if item.id == archivo_id), None)
    if archivo is None or (quien['clase'] != 'personal' and archivo.clase in {'evidencia_visita', 'informe_visita_diagnostico', 'informe_visita_acta', 'minuta_visita'}) or not (puede_ver(fila, quien) or _baja_cierre(fila, archivo, quien) or _baja_adhesion(fila, archivo, quien) or _baja_contrato_entrega(fila, archivo, quien) or _baja_pedido(fila, archivo, quien) or _baja_seguimiento(fila, archivo, quien)):
        raise HTTPException(status_code=404, detail="El archivo no está")
    return FileResponse(carpeta_solicitud(fila.id) / archivo.ruta, filename=archivo.nombre or "documento.pdf")


@router.post("/solicitudes/{solicitud_id}/fo-pb-501-preliminar")
def generar_501_preliminar(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    # El bloqueo serializa regeneraciones simultáneas para una solicitud.
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = exigir_vista(carga(db, solicitud_id), quien)
    contenido = renderizar_501(extraer_datos(fila))
    documento = next((item for item in fila.documentos if item.clase == "fo_pb_501_preliminar"), None)
    carpeta = carpeta_solicitud(fila.id)
    if documento is None:
        documento = DocumentoSolicitud(solicitud_id=fila.id, clase="fo_pb_501_preliminar", titulo="FO-PB-501 preliminar", nombre="FO-PB-501-preliminar.pdf", ruta=f"{uuid4().hex}.pdf", subido_por=quien["id"] or None)
        db.add(documento)
    temporal = carpeta / f"{uuid4().hex}.tmp"
    try:
        temporal.write_bytes(contenido)
        os.replace(temporal, carpeta / documento.ruta)
        db.commit()
    finally:
        temporal.unlink(missing_ok=True)
    db.refresh(documento)
    return {"id": documento.id, "nombre": documento.nombre}


@router.get("/solicitudes/{solicitud_id}/shapefile")
def bajar_shapefile(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    import io
    import zipfile

    fila = exigir_vista(carga(db, solicitud_id), quien)
    carpeta = carpeta_solicitud(fila.id)
    piezas = [carpeta / f"predio{extension}" for extension in (".shp", ".shx", ".dbf", ".prj")]
    if not all(pieza.exists() for pieza in piezas[:3]):
        raise HTTPException(status_code=404, detail="Esta solicitud no tiene shapefile")
    paquete = io.BytesIO()
    with zipfile.ZipFile(paquete, "w") as archivo:
        for pieza in piezas:
            if pieza.exists():
                archivo.write(pieza, pieza.name)
    from fastapi.responses import Response
    return Response(
        content=paquete.getvalue(),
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
    fila = exigir_vista(carga(db, solicitud_id), quien)
    exigir_borrador(fila, quien)
    try:
        puntos = anillo(cuerpo.vertices)
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=422, detail="El predio se dibuja con al menos tres puntos") from exc
    _aplicar_predio(db, fila, puntos)
    marcar(fila, quien)
    db.commit()
    return serializar(carga(db, fila.id), quien)


def _aplicar_predio(db: Session, fila: Solicitud, puntos: list[tuple[float, float]]) -> None:
    for lon, lat in puntos:
        if not (-180 <= lon <= 180 and -90 <= lat <= 90):
            raise HTTPException(status_code=422, detail="El predio tiene que venir en coordenadas geográficas, en grados")
    fila.wkt = a_wkt(puntos)
    fila.superficie_ha = superficie_ha(puntos)
    escribir_shapefile(fila.id, puntos)
    db.execute(
        text("UPDATE solicitud SET geom = ST_GeomFromText(:wkt, 4326) WHERE id = :id"),
        {"wkt": fila.wkt, "id": fila.id},
    )


def _bytes_shape(archivo: UploadFile, extension: str) -> bytes:
    nombre = (archivo.filename or "").lower()
    if not nombre.endswith(extension):
        raise HTTPException(status_code=422, detail=f"Falta el archivo {extension}")
    contenido = archivo.file.read()
    if not contenido:
        raise HTTPException(status_code=422, detail="El archivo está vacío")
    if len(contenido) > 20 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="El archivo pasa de 20 MB")
    return contenido


@router.post("/solicitudes/{solicitud_id}/shapefile")
def shapefile(
    solicitud_id: int,
    shp: UploadFile = File(...),
    shx: UploadFile = File(...),
    dbf: UploadFile = File(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    fila = exigir_vista(carga(db, solicitud_id), quien)
    exigir_borrador(fila, quien)
    try:
        puntos = leer_shapefile(_bytes_shape(shp, ".shp"), _bytes_shape(shx, ".shx"), _bytes_shape(dbf, ".dbf"))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _aplicar_predio(db, fila, puntos)
    marcar(fila, quien)
    db.commit()
    return serializar(carga(db, fila.id), quien)


def _tiene(fila: Solicitud, clase: str, persona_id: int | None = None, nombre: str = "") -> bool:
    for archivo in fila.documentos:
        if archivo.clase != clase:
            continue
        if persona_id is not None and archivo.persona_id != persona_id:
            continue
        if nombre and archivo.nombre != nombre and (archivo.titulo or "") != nombre:
            continue
        return True
    return False


def _criterio_juridico(programa: str) -> str:
    return {
        "CC": "Elegibilidad: tenencia del predio y superficie de 1 a 200 ha. Los formatos FO-PB-501 y FO-PB-502 los llena el sistema.",
        "PSA": "Elegibilidad: tenencia del predio. Este programa no usa el par FO-PB-501/502 como identificador.",
        "RHF": "Elegibilidad: tenencia y predio de al menos 0.5 ha. La restauración integral pide el proyecto técnico.",
        "PS": "Elegibilidad: tenencia. El concepto III pide la constancia de registro de plantación forestal comercial.",
        "MFS": "Elegibilidad: tenencia del predio o funcionamiento legal del centro. La certificación pide oficio de aprovechamiento o certificado vigente.",
    }.get(programa, "Elegibilidad: tenencia del predio y documentación legal de este programa.")


def _lineas_dictamen(fila: Solicitud, revisiones: list[dict], marca: str, emisor: str) -> list[tuple[int, str]]:
    import textwrap
    programa = PROGRAMAS.get(fila.programa, fila.programa)
    conclusion = "Procedente" if marca == "procedente" else "No procedente"
    crudas: list[tuple[int, str]] = [
        (16, "PROBOSQUE"),
        (11, "Unidad Jurídica, de Igualdad de Género y Erradicación de la Violencia"),
        (14, "Dictamen jurídico"),
        (11, "Este documento evalúa la Solicitud Única, el registro de la persona y la documentación legal, y determina si la solicitud es procedente."),
        (11, ""),
        (12, "Solicitud"),
        (11, f"Folio: {fila.folio or 'Sin folio'}"),
        (11, f"Programa: {programa}"),
        (11, _criterio_juridico(fila.programa)),
        (11, f"Persona solicitante: {fila.nombre_solicitante or '-'}"),
        (11, ""),
        (12, "Documentos revisados"),
    ]
    if not revisiones:
        crudas.append((11, "Sin formatos ni documentación legal."))
    for item in revisiones:
        crudas.append((11, f"{item['titulo']}: {'Válido' if item['correcto'] else 'No válido'}"))
        if not item["correcto"] and item.get("nota"):
            crudas.append((11, f"Observaciones: {item['nota']}"))
    crudas.extend([
        (11, ""),
        (12, "Conclusión"),
        (11, conclusion),
        (11, f"Emite: {emisor or 'Unidad Jurídica'}"),
        (11, f"Fecha: {texto_fecha(datetime.now(timezone.utc))} (Ciudad de México)"),
    ])
    return [(tam, parte) for tam, texto in crudas for parte in (textwrap.wrap(texto, 90) or [""])]


def _lineas_visita(fila: Solicitud, informe: dict, titulo: str, conclusion: str, emisor: str, oficina: str, proposito: str) -> list[tuple[int, str]]:
    import textwrap
    resumen = resumen_superficie(fila)
    datos = informe.get("datos") or {}
    crudas: list[tuple[int, str]] = [
        (16, "PROBOSQUE"),
        (11, oficina),
        (14, titulo),
        (11, proposito),
        (11, ""),
        (12, "Solicitud"),
        (11, f"Folio: {fila.folio or 'Sin folio'}"),
        (11, f"Programa: {PROGRAMAS.get(fila.programa, fila.programa)}"),
        (11, f"Predio: {fila.nombre_predio or '-'}"),
        (11, f"Municipio: {fila.municipio or '-'}"),
        (11, f"Superficie propuesta: {(fila.validacion_superficie or {}).get('poligono_solicitante', {}).get('superficie_ha') or (fila.superficie_ha if fila.wkt else 'Sin polígono')} ha"),
        (11, f"Superficie del polígono de visita: {fila.superficie_ha if (fila.validacion_superficie or {}).get('poligono_solicitante') and fila.wkt else 'Sin polígono de visita'} ha"),
        (11, f"Superficie comprobada: {resumen.get('comprobada') or 'Sin comprobar'} ha"),
        (11, f"Fecha: {informe.get('fecha_visita') or 'Sin fecha'}"),
        (11, f"Técnico: {informe.get('tecnico') or '-'}"),
        (11, ""),
        (12, "Datos del terreno"),
    ]
    if not datos:
        crudas.append((11, "Sin datos del terreno."))
    nombres_terreno = {
        "maderable": "Plantación maderable", "navideno": "Plantación navideña", "reforestacion": "Reforestación",
        "templado": "Bosque templado", "tropical": "Bosque tropical caducifolio", "semiarida": "Vegetación semiárida",
        "preservacion_2023": "Preservación 2023", "preservacion_2024": "Preservación 2024", "preservacion_2025": "Preservación 2025",
        "mantenimiento_2023": "Mantenimiento 2023", "mantenimiento_2024": "Mantenimiento 2024", "mantenimiento_2025": "Mantenimiento 2025",
    }
    nombres_zona = {"templada": "zona templada", "semiarida": "zona semiárida", "tropical": "bosque tropical caducifolio", "calida": "zona cálida"}
    for clave, valor in datos.items():
        if clave == "tramos" and isinstance(valor, list):
            for tramo in valor:
                if not isinstance(tramo, dict):
                    continue
                medidas = []
                if tramo.get("densidad") not in (None, ""):
                    medidas.append(f"densidad {tramo['densidad']} %")
                if tramo.get("edad") not in (None, ""):
                    medidas.append(f"edad {tramo['edad']} años")
                if tramo.get("cobertura") not in (None, ""):
                    nombre_cobertura = "cobertura arbolada" if tramo.get("concepto") in {"templado", "tropical", "semiarida"} else "cobertura de bosque natural"
                    medidas.append(f"{nombre_cobertura} {tramo['cobertura']} %")
                if tramo.get("sobrevivencia") not in (None, ""):
                    medidas.append(f"sobrevivencia {tramo['sobrevivencia']} %")
                terreno = nombres_terreno.get(tramo.get("concepto"), tramo.get("concepto"))
                zona = nombres_zona.get(tramo.get("zona") or "")
                crudas.append((11, f"{terreno}, {zona}: {', '.join(medidas) or 'sin medidas'}" if zona else f"{terreno}: {', '.join(medidas) or 'sin medidas'}"))
            continue
        if clave in {"dibujo_poligonos", "dibujo_activo"}:
            continue
        texto = ", ".join(str(parte) for parte in valor) if isinstance(valor, list) else str(valor)
        crudas.append((11, f"{TITULOS_VISITA.get(clave, clave)}: {texto}"))
    if informe.get("observaciones"):
        crudas.extend([(11, ""), (11, f"Observaciones: {informe['observaciones']}")])
    crudas.extend([
        (11, ""),
        (12, "Conclusión"),
        (11, conclusion),
        (11, f"Emite: {emisor or 'Delegación'}"),
        (11, f"Fecha de registro: {texto_fecha(datetime.now(timezone.utc))} (Ciudad de México)"),
    ])
    return [(tam, parte) for tam, texto in crudas for parte in (textwrap.wrap(texto, 90) or [""])]


def _escribir_minuta(db: Session, fila: Solicitud, informe: dict, emisor: str) -> None:
    for documento in list(fila.documentos):
        if documento.clase == "minuta_visita":
            db.delete(documento)
    db.flush()
    titulo = "Minuta de revisión de gabinete" if fila.programa == "MFS" else "Minuta de visita técnica"
    relativo = f"minuta-visita-{uuid4().hex}.pdf"
    (carpeta_solicitud(fila.id) / relativo).write_bytes(pdf_de_lineas(_lineas_visita(
        fila, informe, titulo, "Visita registrada", emisor, f"Delegación {fila.delegacion or '-'}",
        "Este documento registra el polígono, la superficie y los datos del terreno que la delegación recaba para el dictamen técnico.",
    )))
    db.add(DocumentoSolicitud(
        solicitud_id=fila.id, clase="minuta_visita", nombre=f"{titulo}.pdf", titulo=titulo, subido_por=None, ruta=relativo,
    ))
    db.flush()
    db.expire(fila, ["documentos"])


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
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = exigir_vista(carga(db, solicitud_id), quien)
    if fila.estado != "recibida":
        raise HTTPException(status_code=409, detail="Solo se dictamina una solicitud ya recibida")
    marca = procede.strip().lower()
    if marca not in {"procedente", "no_procedente"}:
        raise HTTPException(status_code=422, detail="La marca es procedente o no procedente")
    try:
        crudas = json.loads(documentos or "[]")
        marcas = [MarcaDocumento(**item) for item in crudas]
    except (TypeError, ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(status_code=422, detail="La revisión de documentos no se pudo leer") from exc
    _comprobar_versiones(fila.revision_juridica, marcas)
    revisiones = _revision(
        fila,
        marcas,
        "Un dictamen procedente no lleva apartados marcados con tache" if marca == "procedente" else "",
        solo_juridico=True,
    )
    fila.revision_juridica = finalizar(fila.revision_juridica, revisiones, 'unidad_juridica', quien['id'])
    for documento in list(fila.documentos):
        if documento.clase == "fo_pb_505":
            db.delete(documento)
    db.flush()
    relativo = f"dictamen-juridico-{uuid4().hex}.pdf"
    (carpeta_solicitud(fila.id) / relativo).write_bytes(pdf_de_lineas(_lineas_dictamen(fila, revisiones, marca, emisor.strip())))
    db.add(
        DocumentoSolicitud(
            solicitud_id=fila.id,
            clase="fo_pb_505",
            nombre="Dictamen jurídico.pdf",
            titulo="Dictamen jurídico",
            subido_por=quien["id"],
            ruta=relativo,
        )
    )
    fila.dictamen_juridico = marca
    fila.estado = "dictaminada_juridico"
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    uniformar_nombres(fila)
    db.commit()
    return serializar(carga(db, fila.id), quien)


def _solicitud_para_validar_superficie(solicitud_id: int, db: Session, quien: dict):
    exige(quien, {"delegacion"})
    if not quien["id"]:
        raise HTTPException(status_code=403, detail="Falta la identidad del responsable")
    fila = exigir_vista(carga(db, solicitud_id), quien)
    if fila.delegacion != quien["delegacion"] or fila.estado != "recibida":
        raise HTTPException(status_code=403, detail="Solo la delegación correspondiente puede validar una solicitud recibida")
    return fila


def _consulta_informe_visita(solicitud_id: int, db: Session, quien: dict):
    exige(quien, {'delegacion', 'area_tecnica', 'coordinacion_delegaciones', 'unidad_juridica', 'comite', 'super_admin'})
    return exigir_vista(carga(db, solicitud_id), quien)


@router.get('/solicitudes/{solicitud_id}/informe-visita')
def consultar_informe_visita(solicitud_id: int, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    fila = _consulta_informe_visita(solicitud_id, db, quien)
    return {'informe': fila.informe_visita, 'superficie': resumen_superficie(fila), 'documentos': [
        {'id': doc.id, 'nombre': doc.nombre, 'clase': doc.clase, 'titulo': doc.titulo}
        for doc in fila.documentos if doc.clase in {'evidencia_visita', 'informe_visita_diagnostico', 'informe_visita_acta', 'minuta_visita'}]}


@router.put('/solicitudes/{solicitud_id}/informe-visita')
def guardar_informe_visita(solicitud_id: int, cuerpo: InformeVisitaEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = _solicitud_para_validar_superficie(solicitud_id, db, quien)
    previo = fila.informe_visita or {}
    if cuerpo.version != previo.get('version', 0):
        raise HTTPException(409, 'El informe fue modificado; recarga antes de guardar')
    if cuerpo.estado not in {'borrador', 'finalizado'}:
        raise HTTPException(422, 'Estado de informe inválido')
    datos = validar_informe_visita(fila, cuerpo)
    autorizados = {doc.id for doc in fila.documentos if doc.clase in {'evidencia_visita', 'informe_visita_diagnostico', 'informe_visita_acta', 'minuta_visita'}}
    if not set(cuerpo.documentos) <= autorizados:
        raise HTTPException(422, 'El documento no corresponde al expediente')
    if cuerpo.estado == 'finalizado' and (not cuerpo.tecnico.strip() or (fila.programa != 'MFS' and cuerpo.fecha_visita is None)):
        raise HTTPException(422, 'Indica el técnico y la fecha efectiva para finalizar')
    if cuerpo.estado == 'finalizado' and not fila.wkt:
        raise HTTPException(422, 'Falta el polígono de la visita')
    if cuerpo.estado == 'finalizado' and fila.programa != 'MFS' and resumen_superficie(fila).get('comprobada') is None:
        raise HTTPException(422, 'Falta la superficie comprobada')
    historial = list(previo.get('historial') or [])
    if previo:
        historial.append({k: v for k, v in previo.items() if k != 'historial'})
    fila.informe_visita = {'version': cuerpo.version + 1, 'estado': cuerpo.estado, 'programa': fila.programa,
        'modalidad': {k: v for k, v in (fila.datos_tecnicos or {}).items() if any(x in k for x in ('modalidad', 'preservacion', 'mantenimiento'))}, 'fecha_visita': cuerpo.fecha_visita.isoformat() if cuerpo.fecha_visita else None,
        'tecnico': cuerpo.tecnico.strip(), 'observaciones': cuerpo.observaciones.strip(), 'datos': datos,
        'documentos': list(dict.fromkeys(cuerpo.documentos)), 'capturista_id': quien['id'],
        'registrado_en': datetime.now(timezone.utc).isoformat(), 'historial': historial}
    _escribir_minuta(db, fila, fila.informe_visita, cuerpo.responsable_nombre.strip())
    db.commit()
    return consultar_informe_visita(solicitud_id, db, quien)


@router.post('/solicitudes/{solicitud_id}/informe-visita/shapefile')
def shapefile_visita(
    solicitud_id: int,
    shp: UploadFile = File(...),
    shx: UploadFile = File(...),
    dbf: UploadFile = File(...),
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    fila = _solicitud_para_validar_superficie(solicitud_id, db, quien)
    try:
        puntos = leer_shapefile(_bytes_shape(shp, ".shp"), _bytes_shape(shx, ".shx"), _bytes_shape(dbf, ".dbf"))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    _conservar_poligono_solicitante(fila)
    _aplicar_predio(db, fila, puntos)
    marcar(fila, quien)
    db.commit()
    return consultar_informe_visita(solicitud_id, db, quien)


@router.post('/solicitudes/{solicitud_id}/informe-visita/poligono')
def poligono_visita(solicitud_id: int, cuerpo: PoligonoEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    fila = _solicitud_para_validar_superficie(solicitud_id, db, quien)
    try:
        puntos = anillo(cuerpo.vertices)
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(status_code=422, detail="El predio se dibuja con al menos tres puntos") from exc
    _conservar_poligono_solicitante(fila)
    _aplicar_predio(db, fila, puntos)
    marcar(fila, quien)
    db.commit()
    return consultar_informe_visita(solicitud_id, db, quien)


@router.post('/solicitudes/{solicitud_id}/informe-visita/documentos')
def documento_informe_visita(solicitud_id: int, tipo: str = Form(...), archivo: UploadFile = File(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    fila = _solicitud_para_validar_superficie(solicitud_id, db, quien)
    if tipo not in {'diagnostico', 'acta'}:
        raise HTTPException(422, 'Tipo de documento inválido')
    ruta, nombre = guardar_pdf(fila.id, archivo)
    db.add(DocumentoSolicitud(solicitud_id=fila.id, clase=f'informe_visita_{tipo}', nombre=nombre, titulo='Diagnóstico técnico' if tipo == 'diagnostico' else 'Acta o minuta', subido_por=quien['id'], ruta=ruta))
    db.commit()
    return consultar_informe_visita(solicitud_id, db, quien)


def _comprobada_valida(cuerpo: ValidacionSuperficieEntrada):
    comprobada = numero_superficie(cuerpo.comprobada)
    if cuerpo.comprobada is not None and str(cuerpo.comprobada).strip() and comprobada is None:
        raise HTTPException(status_code=422, detail="La superficie comprobada debe ser un número finito no negativo")
    return comprobada


@router.post("/solicitudes/{solicitud_id}/validacion-superficie/calcular")
def calcular_superficie(solicitud_id: int, cuerpo: ValidacionSuperficieEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    fila = _solicitud_para_validar_superficie(solicitud_id, db, quien)
    return resumen_superficie(fila, _comprobada_valida(cuerpo))


@router.post("/solicitudes/{solicitud_id}/validacion-superficie/evidencia")
def evidencia_visita(solicitud_id: int, archivo: UploadFile = File(...), db: Session = Depends(sesion), quien: dict = Depends(actor)):
    fila = _solicitud_para_validar_superficie(solicitud_id, db, quien)
    ruta, nombre = guardar_pdf(fila.id, archivo)
    db.add(DocumentoSolicitud(solicitud_id=fila.id, clase="evidencia_visita", nombre=nombre, titulo="Evidencia o diagnóstico de visita", subido_por=quien["id"], ruta=ruta))
    db.commit()
    return serializar(carga(db, fila.id), quien)


@router.put("/solicitudes/{solicitud_id}/validacion-superficie")
def validar_superficie(solicitud_id: int, cuerpo: ValidacionSuperficieEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = _solicitud_para_validar_superficie(solicitud_id, db, quien)
    comprobada = _comprobada_valida(cuerpo)
    rechazo = limite_superficie(fila, comprobada)
    if rechazo:
        raise HTTPException(status_code=422, detail=rechazo)
    resumen = resumen_superficie(fila, comprobada)
    observaciones = cuerpo.observaciones.strip()
    if resumen["resultado"] in {"deficit", "excedente"} and not observaciones:
        raise HTTPException(status_code=422, detail="Escribe las observaciones técnicas")
    clave, declarada = superficie_declarada(fila)
    registro = dict(fila.validacion_superficie or {})
    historial = list(registro.get("historial") or [])
    if registro.get("fecha_validacion"):
        historial.append({k: registro.get(k) for k in ("campo_declarado", "declarada", "geografica_inicial", "comprobada", "resultado", "observaciones", "responsable_id", "fecha_validacion")})
    registro["historial"] = historial
    registro.setdefault("campo_declarado", clave)
    registro.setdefault("declarada", str(declarada) if declarada is not None else None)
    registro.setdefault("geografica_inicial", str(fila.superficie_ha) if fila.wkt and numero_superficie(fila.superficie_ha) is not None else None)
    registro.update({"comprobada": str(comprobada) if comprobada is not None else None, "resultado": resumen["resultado"],
        "observaciones": observaciones, "responsable_id": quien["id"], "fecha_validacion": datetime.now(timezone.utc).isoformat()})
    fila.validacion_superficie = registro
    db.commit()
    return resumen_superficie(fila)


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
    fila = exigir_vista(carga(db, solicitud_id), quien)
    if fila.estado != "dictaminada_juridico" or fila.dictamen_juridico != "procedente":
        raise HTTPException(status_code=409, detail="Solo se dictamina en lo técnico una solicitud con dictamen jurídico procedente")
    valor = marca.strip().lower()
    if valor not in {"factible", "no_factible"}:
        raise HTTPException(status_code=422, detail="La marca es factible o no factible")
    superficie = numero_superficie(superficie_factible)
    if superficie_factible.strip() and superficie is None:
        raise HTTPException(status_code=422, detail="La superficie factible debe ser un número finito no negativo")
    if valor == "factible" and superficie is None:
        raise HTTPException(status_code=422, detail="Registra la superficie técnicamente factible")
    comparacion = resumen_superficie(fila)
    declarada = numero_superficie(comparacion["declarada"])
    comprobada = numero_superficie(comparacion["comprobada"])
    if superficie is not None and declarada is not None and superficie > declarada:
        raise HTTPException(status_code=422, detail="La superficie factible no puede superar la solicitada")
    if superficie is not None and comprobada is not None and superficie > comprobada:
        raise HTTPException(status_code=422, detail="La superficie factible no puede superar la comprobada en campo")
    referencia = comprobada if comprobada is not None else declarada
    if superficie is not None and referencia is not None and superficie < referencia and not justificacion_superficie.strip():
        raise HTTPException(status_code=422, detail="Justifica las superficies excluidas o los ajustes")
    gabinete = {}
    if fila.programa in {"PSA", "MFS"}:
        limpio = puntuacion.strip()
        if not limpio.isdigit() or int(limpio) > 100:
            raise HTTPException(status_code=422, detail="La puntuación de gabinete va de 0 a 100")
        gabinete["puntuacion"] = int(limpio)
    if fila.programa == "RHF" and conceptos.strip():
        try:
            crudos = json.loads(conceptos)
        except json.JSONDecodeError as exc:
            raise HTTPException(status_code=422, detail="La factibilidad por concepto no se pudo leer") from exc
        permitidos = {"modalidad_uno", "modalidad_dos", "bosques_agua", "preservacion"}
        if not isinstance(crudos, dict) or not crudos or set(crudos) - permitidos:
            raise HTTPException(status_code=422, detail="La factibilidad por concepto no corresponde a Restauración")
        limpios = {}
        for clave_concepto, marca_concepto in crudos.items():
            valor_concepto = str(marca_concepto).strip().lower()
            if valor_concepto not in {"factible", "no_factible"}:
                raise HTTPException(status_code=422, detail="Cada concepto es factible o no factible")
            limpios[clave_concepto] = valor_concepto
        if valor == "factible" and not any(item == "factible" for item in limpios.values()):
            raise HTTPException(status_code=422, detail="Una solicitud factible necesita al menos un concepto factible")
        gabinete["conceptos"] = limpios
    if superficie_arbolada.strip():
        arbolada = numero_superficie(superficie_arbolada)
        if arbolada is None:
            raise HTTPException(status_code=422, detail="La superficie arbolada debe ser un número finito no negativo")
        gabinete["superficie_arbolada"] = str(arbolada)
    for clave, texto in (("anp_federal", anp_federal), ("aprovechamiento_permitido", aprovechamiento_permitido), ("sobreposicion", sobreposicion_gabinete)):
        if texto.strip():
            marca_gabinete = texto.strip().lower()
            if marca_gabinete not in {"si", "no"}:
                raise HTTPException(status_code=422, detail="La revisión de gabinete usa sí o no")
            gabinete[clave] = marca_gabinete
    for documento in list(fila.documentos):
        if documento.clase == "dictamen_tecnico":
            db.delete(documento)
    db.flush()
    conclusion = "Factible" if valor == "factible" else "No factible"
    informe = dict(fila.informe_visita or {})
    informe["tecnico"] = (fila.informe_visita or {}).get("tecnico") or ""
    relativo = f"dictamen-tecnico-{uuid4().hex}.pdf"
    (carpeta_solicitud(fila.id) / relativo).write_bytes(pdf_de_lineas(_lineas_visita(
        fila, informe, "Dictamen técnico",
        f"{conclusion}. Superficie factible: {superficie if superficie is not None else 'Sin superficie'} ha. {('Superficies excluidas: ' + str(numero_superficie(justificacion_superficie)) + ' ha.') if numero_superficie(justificacion_superficie) is not None else justificacion_superficie.strip()}".strip(),
        emisor.strip() or "Área técnica", "Área responsable del programa",
        "Este documento evalúa las condiciones del predio con el polígono de campo, la superficie comprobada y el diagnóstico de la delegación, y determina si la solicitud es factible.",
    )))
    db.add(
        DocumentoSolicitud(
            solicitud_id=fila.id,
            clase="dictamen_tecnico",
            nombre="Dictamen técnico.pdf",
            titulo="Dictamen técnico",
            subido_por=quien["id"],
            ruta=relativo,
        )
    )
    fila.dictamen_tecnico = valor
    registro = dict(fila.validacion_superficie or {})
    registro["dictamen_superficie"] = {"superficie_factible": str(superficie) if superficie is not None else None,
        "justificacion": justificacion_superficie.strip(), "fundamentacion": fundamentacion.strip(),
        "excepciones": excepciones.strip(), "responsable_id": quien["id"], "fecha_dictamen": datetime.now(timezone.utc).isoformat(), **gabinete}
    fila.validacion_superficie = registro
    fila.estado = "dictaminada_tecnico"
    marcar(fila, quien)
    db.flush()
    db.expire(fila, ["documentos"])
    uniformar_nombres(fila)
    db.commit()
    return serializar(carga(db, fila.id), quien)


@router.put('/solicitudes/{solicitud_id}/visita')
def programar_visita(solicitud_id: int, cuerpo: CitaVisitaEntrada, db: Session = Depends(sesion), quien: dict = Depends(actor)):
    exige(quien, {'area_tecnica'})
    if not quien['id']:
        raise HTTPException(status_code=403, detail='Falta la identidad del responsable')
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = exigir_vista(carga(db, solicitud_id), quien)
    if fila.programa == 'MFS':
        raise HTTPException(status_code=409, detail='Este programa no utiliza la cita de campo')
    if fila.estado not in {'recibida', 'dictaminada_juridico', 'dictaminada_tecnico'}:
        raise HTTPException(status_code=409, detail='La solicitud debe estar recibida y en revisión')
    lugar = cuerpo.lugar.strip()
    if not lugar or len(lugar) > 200:
        raise HTTPException(status_code=422, detail='Registra el lugar de encuentro')
    hora = cuerpo.hora.strip()
    if hora and not re.fullmatch(r'(?:[01]\d|2[0-3]):[0-5]\d', hora):
        raise HTTPException(status_code=422, detail='La hora debe tener formato HH:MM')
    anterior = dict(fila.cita_visita or {})
    if (anterior and fila.fecha_visita == cuerpo.fecha and fila.lugar_visita == lugar
            and anterior.get('hora', '') == hora and anterior.get('tecnico', '') == cuerpo.tecnico.strip()
            and anterior.get('indicaciones', '') == cuerpo.indicaciones.strip()):
        return serializar(fila, quien)
    historial = list(anterior.get('historial') or [])
    if fila.fecha_visita or fila.lugar_visita:
        historial.append({'fecha': fila.fecha_visita.isoformat() if fila.fecha_visita else None,
                          'lugar': fila.lugar_visita, **{k: v for k, v in anterior.items() if k != 'historial'}})
    fila.fecha_visita = cuerpo.fecha
    fila.lugar_visita = lugar
    ahora = datetime.now(timezone.utc)
    responsable = cuerpo.responsable_nombre.strip() or f'Usuario {quien["id"]}'
    import textwrap
    lineas = [(18, 'PROBOSQUE'), (13, 'Comprobante provisional de programación de visita'),
              (10, 'PROPUESTA PENDIENTE DE VALIDACIÓN INSTITUCIONAL'),
              (10, 'Este documento acredita la programación, no la realización de la visita.'),
              (11, f'Folio: {fila.folio or "Sin folio"}'), (11, f'Programa: {PROGRAMAS.get(fila.programa, fila.programa)}'),
              (11, f'Interesado: {fila.nombre_solicitante}'), (11, f'Predio: {fila.nombre_predio}'),
              (11, f'Municipio: {fila.municipio}'), (11, f'Delegación: {fila.delegacion}'),
              (11, f'Fecha de visita: {cuerpo.fecha.strftime("%d/%m/%Y")}'), (11, f'Lugar: {lugar}'),
              (11, f'Hora: {hora or "No indicada"}'), (11, f'Técnico asignado: {cuerpo.tecnico.strip() or "No indicado"}'),
              (11, f'Responsable: {responsable}'), (11, f'Emisión: {texto_fecha(ahora)} (Ciudad de México)'),
              *[(11, x) for x in textwrap.wrap('Indicaciones: ' + (cuerpo.indicaciones.strip() or 'Sin indicaciones'), 85)]]
    relativo = f'visita-{uuid4().hex}.pdf'
    ruta = carpeta_solicitud(fila.id) / relativo
    lineas = [(tam, parte) for tam, texto in lineas for parte in (textwrap.wrap(texto, 85) or [''])]
    ruta.write_bytes(pdf_de_lineas(lineas))
    documento = DocumentoSolicitud(solicitud_id=fila.id, clase='comprobante_visita', titulo='Comprobante provisional de visita',
                                   nombre='Comprobante provisional de visita.pdf', ruta=relativo, subido_por=quien['id'])
    db.add(documento)
    try:
        db.flush()
        fila.cita_visita = {'hora': hora, 'tecnico': cuerpo.tecnico.strip(), 'indicaciones': cuerpo.indicaciones.strip(),
                            'responsable_id': quien['id'], 'responsable_nombre': responsable, 'modificado_en': ahora.isoformat(),
                            'comprobante_id': documento.id, 'historial': historial}
        marcar(fila, quien)
        db.commit()
    except Exception:
        db.rollback()
        ruta.unlink(missing_ok=True)
        raise
    return serializar(carga(db, solicitud_id), quien)


@router.post("/solicitudes/{solicitud_id}/comprobante")
def guardar_comprobante(
    solicitud_id: int,
    cuerpo: ComprobanteEntrada,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = exigir_vista(carga(db, solicitud_id), quien)
    exigir_enviada(fila, quien)
    quien_recibio = cuerpo.quien_recibio.strip()
    lugar = (fila.nombre_predio or "").strip() or (fila.municipio or "").strip()
    if cuerpo.fecha_visita < datetime.now(ZoneInfo("America/Mexico_City")).date():
        raise HTTPException(status_code=422, detail="La fecha de la visita es hoy o un día posterior")
    if not quien_recibio or not lugar:
        raise HTTPException(status_code=422, detail="Faltan quien recibió o el nombre del predio")
    folio = siguiente_folio(db, fila)
    _comprobar_versiones(fila.revision_delegacion, cuerpo.documentos)
    revisiones = _revision(
        fila,
        cuerpo.documentos,
        "Hay apartados marcados con tache. Esos se envían con Pedir corrección",
        {"acuse"},
    )
    fila.revision_delegacion = finalizar(fila.revision_delegacion, revisiones, 'delegacion', quien['id'])
    fila.folio = folio
    fila.quien_recibio = quien_recibio
    fila.fecha_recepcion = date.today()
    fila.observaciones = cuerpo.observaciones.strip()
    fila.lugar_visita = lugar
    fila.fecha_visita = cuerpo.fecha_visita
    fila.estado = "recibida"
    marcar(fila, quien)
    escribir_acuse_recepcion(db, fila)
    actualizar_501(db, fila)
    db.flush()
    db.expire(fila, ["documentos"])
    uniformar_nombres(fila)
    db.commit()
    return serializar(carga(db, fila.id), quien)


@router.post("/solicitudes/{solicitud_id}/correccion")
def pedir_correccion(
    solicitud_id: int,
    cuerpo: CorreccionEntrada,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    db.execute(select(Solicitud.id).where(Solicitud.id == solicitud_id).with_for_update()).first()
    fila = exigir_vista(carga(db, solicitud_id), quien)
    if cuerpo.origen == "visita":
        exige(quien, {"delegacion"})
        if fila.estado != "recibida" or (fila.dictamen_juridico or "").strip() or fila.delegacion != quien["delegacion"]:
            raise HTTPException(status_code=409, detail="La corrección de la visita se pide con la solicitud recibida, de esa delegación y sin dictamen jurídico")
        texto = cuerpo.correccion.strip()
        if not texto:
            raise HTTPException(status_code=422, detail="Escribe la corrección de la visita")
        fila.correccion = texto
        fila.fecha_limite_subsanacion = cuerpo.fecha_limite
        fila.estado = "subsanacion"
        marcar(fila, quien)
        db.commit()
        return serializar(carga(db, fila.id), quien)
    exigir_enviada(fila, quien)
    _comprobar_versiones(fila.revision_delegacion, cuerpo.documentos)
    marcas = _revision(fila, cuerpo.documentos, omitir={"acuse"})
    if any(not marca['correcto'] and not marca.get('nota_subsanacion') for marca in marcas):
        raise HTTPException(status_code=422, detail='Escribe las observaciones de cada apartado no aprobado')
    texto = _texto_correccion(cuerpo.correccion, marcas)
    if not texto:
        raise HTTPException(status_code=422, detail="Escribe la corrección general o qué tiene mal el documento")
    fila.revision_delegacion = finalizar(fila.revision_delegacion, marcas, 'delegacion', quien['id'], subsanacion=True)
    fila.correccion = texto
    fila.fecha_limite_subsanacion = cuerpo.fecha_limite
    fila.estado = "subsanacion"
    marcar(fila, quien)
    db.commit()
    return serializar(carga(db, fila.id), quien)


def _validar_psa(fila: Solicitud) -> None:
    if fila.programa != "PSA":
        return
    datos = fila.datos_tecnicos or {}
    anio = (datos.get("anio_convenio") or "").strip()
    if not re.fullmatch(r"\d{4}", anio) or not 1990 <= int(anio) <= 2100:
        raise HTTPException(status_code=422, detail="El año del convenio se escribe con cuatro dígitos")
    tope = numero_superficie(fila.superficie_ha) if fila.superficie_ha is not None else None
    if tope is None:
        raise HTTPException(status_code=422, detail="Falta el polígono del predio para comparar las superficies")
    for clave, nombre in (("superficie_estatal", "La superficie estatal"), ("superficie_conafor", "La superficie del convenio")):
        numero = numero_superficie(str(datos.get(clave) or "").replace(",", "."))
        if numero is None:
            raise HTTPException(status_code=422, detail=f"{nombre} no es un número")
        if numero > tope:
            raise HTTPException(status_code=422, detail=f"{nombre} no puede ser mayor que el polígono del predio")


@router.post("/solicitudes/{solicitud_id}/enviar")
def enviar(
    solicitud_id: int,
    cuerpo: EnvioEntrada,
    db: Session = Depends(sesion),
    quien: dict = Depends(actor),
):
    fila = exigir_vista(carga(db, solicitud_id), quien)
    exigir_borrador(fila, quien)
    papeles = {persona.papel: persona for persona in fila.personas}
    faltan = OBLIGADOS[fila.tipo] - set(papeles)
    if faltan:
        raise HTTPException(status_code=422, detail="Faltan personas de la solicitud")
    segunda = papeles.get("segunda")
    if fila.tipo == "nucleo_agrario" and segunda is not None and segunda.nombre.strip():
        oficiales = {papeles[papel].nombre.strip().lower() for papel in ("titular", "secretaria", "tesoreria") if papel in papeles}
        if segunda.nombre.strip().lower() not in oficiales:
            raise HTTPException(
                status_code=422,
                detail="En un núcleo agrario la segunda persona beneficiaria es del comisariado",
            )
    carta = CARTA & set(papeles) if (fila.datos_tecnicos or {}).get("carta_poder_activa", "si") == "si" else set()
    if (carta or (fila.datos_tecnicos or {}).get("carta_poder_activa") == "si") and carta != CARTA:
        raise HTTPException(status_code=422, detail="La carta poder necesita otorgante, apoderado y dos testigos")
    requisitos = requisitos_documentales(fila, fila.personas, fila.documentos, cuerpo.documentos)
    faltantes = [item["nombre"] for item in requisitos if item["obligatorio"] and not item["cargado"]]
    if faltantes:
        raise HTTPException(status_code=422, detail="Faltan documentos: " + ", ".join(faltantes))
    if not fila.wkt:
        raise HTTPException(status_code=422, detail="Falta dibujar el predio")
    if not fila.nombre_predio.strip():
        raise HTTPException(status_code=422, detail="Falta el nombre del predio")
    if fila.etiqueta not in ETIQUETAS or not fila.etiqueta:
        raise HTTPException(status_code=422, detail="Falta la etiqueta del formato")
    if not _grupos_validos(fila.grupo, exigir=True):
        raise HTTPException(status_code=422, detail="Falta el grupo de quien solicita")
    if not fila.declaratoria_sin_litigio:
        raise HTTPException(status_code=422, detail="Falta la declaratoria de que no hay litigio ni condicionante")
    if not fila.aviso_privacidad:
        raise HTTPException(status_code=422, detail="Falta aceptar el aviso de privacidad")
    _validar_psa(fila)
    _marcar_enviada(db, fila, quien)
    db.commit()
    return serializar(carga(db, fila.id), quien)
