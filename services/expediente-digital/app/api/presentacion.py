"""Proyección de una solicitud al contrato de respuesta de la API."""

from app.aplicacion.revision import comunicaciones, publico
from app.general.cierre import piezas as piezas_cierre
from app.general.geometria import vertices_de
from app.general.periodo import CLASES_CIERRE
from app.general.resumen import resumen_expediente
from app.general.superficie_solicitud import resumen_superficie
from app.infraestructura.documentos.acuse import texto_fecha
from app.infraestructura.documentos.formato_llenado import CLASES as CLASES_LLENADO
from app.infraestructura.persistencia.nombres import titulo_de
from app.infraestructura.persistencia.solicitudes import CAMPOS_PERSONA
from app.programas.periodo import CLASES_ANEXO, CLASES_INFORME, CLASES_PERIODO, periodo_de, piezas_anexo, pide_clabe


def par_poligonos(fila) -> tuple[dict | None, dict | None]:
    actual = (
        {"superficie_ha": str(fila.superficie_ha) if fila.superficie_ha is not None else None, "vertices": vertices_de(fila.wkt)}
        if fila.wkt
        else None
    )
    propuesto = (fila.validacion_superficie or {}).get("poligono_solicitante")
    if propuesto:
        return propuesto, actual
    return actual, None


def _contrato(fila) -> dict | None:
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


def _anexos(fila) -> list[dict]:
    por_clase = {documento.clase: documento for documento in fila.documentos if documento.clase in CLASES_ANEXO}
    return [
        {"clave": clave, "titulo": titulo, "documento_id": por_clase[clase].id if clase in por_clase else None}
        for clave, clase, titulo in piezas_anexo(fila)
    ]


def _informe(fila) -> dict:
    piezas = periodo_de(fila.programa).informe
    por_clase = {documento.clase: documento for documento in fila.documentos if documento.clase in CLASES_INFORME}
    return {
        "marca": fila.informe_marca or "",
        "correccion": fila.informe_correccion or "",
        "archivos": [
            {"clave": clave, "titulo": titulo, "documento_id": por_clase[clase].id if clase in por_clase else None}
            for clave, clase, titulo in piezas
        ],
    }


def _quejas(fila) -> list[dict]:
    return [
        {"id": queja.id, "texto": queja.texto, "respuesta": queja.respuesta or ""}
        for queja in sorted(fila.quejas, key=lambda item: item.id)
    ]


def _entregas(fila) -> list[dict]:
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


def _resolucion(fila) -> dict | None:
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


def serializar(fila, quien: dict | None = None) -> dict:
    personal = bool(quien and quien.get("clase") == "personal")
    poligono_solicitante, poligono_visita = par_poligonos(fila)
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
        "verificacion": [],  # Campo histórico sin piezas configuradas.
        "informe": _informe(fila),
        "periodo": resumen_expediente(fila),
        "pide_clabe": pide_clabe(fila),
        "anexos": _anexos(fila),
        "cierre": piezas_cierre(fila),
        "quejas": _quejas(fila),
        "revision_delegacion": (fila.revision_delegacion or [])
        if quien and quien.get("clase") == "personal"
        else publico(fila.revision_delegacion, fila.correccion or ""),
        "revision_juridica": (fila.revision_juridica or []) if quien and quien.get("clase") == "personal" else [],
        "cita_visita": fila.cita_visita,
        "informe_visita": fila.informe_visita if quien and quien.get("clase") == "personal" else None,
        "minuta_visita": next(
            ({"id": archivo.id, "nombre": archivo.nombre, "titulo": archivo.titulo} for archivo in fila.documentos if archivo.clase == "minuta_visita"),
            None,
        )
        if personal
        else None,
        "diagnostico_visita": [
            {"id": archivo.id, "nombre": archivo.nombre, "titulo": archivo.titulo}
            for archivo in fila.documentos
            if archivo.clase in {"evidencia_visita", "informe_visita_diagnostico"}
        ]
        if personal
        else [],
        "poligono_solicitante": poligono_solicitante,
        "poligono_visita": poligono_visita,
        "comunicaciones_subsanacion": comunicaciones(fila.revision_delegacion, fila.correccion or ""),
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
            for persona in fila.personas
            if not persona.papel.startswith("anterior_")
        ],
        "firma_codigo": fila.firma_codigo or "",
        "formatos": [
            {"id": archivo.id, "nombre": archivo.nombre, "titulo": archivo.titulo or titulo_de(archivo, {persona.id: persona for persona in fila.personas})}
            for archivo in fila.documentos
            if archivo.clase in CLASES_LLENADO
        ],
        "fo_pb_501_preliminar": next(
            ({"id": archivo.id, "nombre": archivo.nombre} for archivo in fila.documentos if archivo.clase == "fo_pb_501_preliminar"),
            None,
        ),
        "archivos": [
            {
                "id": archivo.id,
                "clase": archivo.clase,
                "nombre": archivo.nombre,
                "titulo": archivo.titulo or titulo_de(archivo, {persona.id: persona for persona in fila.personas}),
                "persona_id": archivo.persona_id,
            }
            for archivo in fila.documentos
            if archivo.clase
            not in {
                "fo_pb_501_preliminar",
                "comprobante_visita",
                "informe_visita_diagnostico",
                "informe_visita_acta",
                "minuta_visita",
                *CLASES_LLENADO,
                "acuerdo_comite",
                "contrato",
                "evidencia_compromiso",
                "comprobante_entrega",
                "oficio_pago",
                *CLASES_PERIODO,
                *CLASES_CIERRE,
                *CLASES_ANEXO,
            }
            and not (archivo.clase == "evidencia_visita" and quien and quien.get("clase") == "solicitante")
        ],
    }
