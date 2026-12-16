"""Reglas de descarga de documentos del expediente.

Cada función decide con los datos del agregado, la política del programa y el
puesto del responsable. La ruta solo convierte la decisión en respuesta HTTP.
"""

from app.general.acceso import puede_ver
from app.general.periodo import CLASES_CIERRE, beneficiaria_activa, en_periodo
from app.programas.periodo import CLASES_PERIODO, autorizado_pago

CLASES_ADHESION = {"contrato_adhesion", "metas_520_b", "metas_520_a", "contrato_asesor", "documento_bancario"}
CLASES_RESERVADAS_VISITA = {"evidencia_visita", "informe_visita_diagnostico", "informe_visita_acta", "minuta_visita"}


def puede_bajar_cierre(fila, archivo, quien: dict) -> bool:
    return bool(fila.cierre_tipo) and archivo.clase in CLASES_CIERRE and quien["puesto"] in {"gestion_documental", "uippe"}


def puede_bajar_contrato_entrega(fila, archivo, quien: dict) -> bool:
    if archivo.clase not in {"contrato_adhesion", "contrato"}:
        return False
    en_expediente = beneficiaria_activa(fila)
    if not en_expediente and not (fila.contrato is not None and fila.contrato.formalizado):
        return False
    return autorizado_pago(fila, quien.get("puesto"))


def puede_bajar_seguimiento(fila, archivo, quien: dict) -> bool:
    if archivo.clase not in CLASES_PERIODO or not en_periodo(fila):
        return False
    puesto = quien.get("puesto")
    if puesto == "seguimiento":
        return True
    if puesto == "delegacion":
        return fila.delegacion == quien.get("delegacion")
    return False


def puede_bajar_pedido(fila, archivo, quien: dict) -> bool:
    if quien.get("clase") != "personal" or archivo.clase not in {
        "oficio_pago", "comprobante_entrega", "contrato_adhesion", "contrato", "identificacion", "dictamen_tecnico",
    }:
        return False
    tiene_contrato = any(documento.clase == "contrato_adhesion" for documento in fila.documentos) or (
        fila.contrato is not None and fila.contrato.formalizado
    )
    aprobada = fila.resolucion is not None and fila.resolucion.resultado == "aprobada" and fila.estado in {
        "resuelta", "formalizada", "seguimiento", "cerrada", "archivada",
    }
    if not tiene_contrato or not (aprobada or (fila.contrato is not None and fila.contrato.formalizado)):
        return False
    puesto = quien.get("puesto")
    if puesto == "delegacion":
        return fila.delegacion == quien.get("delegacion")
    if puesto == "area_tecnica":
        return True
    return autorizado_pago(fila, puesto)


def puede_bajar_adhesion(fila, archivo, quien: dict) -> bool:
    return (
        quien.get("puesto") == "area_tecnica"
        and archivo.clase in CLASES_ADHESION
        and fila.estado == "resuelta"
        and fila.resolucion is not None
        and fila.resolucion.resultado == "aprobada"
    )


def puede_bajar(fila, archivo, quien: dict) -> bool:
    if quien.get("clase") != "personal" and archivo.clase in CLASES_RESERVADAS_VISITA:
        return False
    return (
        puede_ver(fila, quien)
        or puede_bajar_cierre(fila, archivo, quien)
        or puede_bajar_adhesion(fila, archivo, quien)
        or puede_bajar_contrato_entrega(fila, archivo, quien)
        or puede_bajar_pedido(fila, archivo, quien)
        or puede_bajar_seguimiento(fila, archivo, quien)
    )
