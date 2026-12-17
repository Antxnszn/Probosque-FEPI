"""Reglas de acceso al expediente según el puesto y la titularidad.

No conocen HTTP ni la sesión de base de datos: reciben filas del agregado y la
identidad ya resuelta por el adaptador de la API.
"""

from app.general.periodo import contrato_en_expediente
from app.programas.periodo import autorizado_pago, es_navidad

CONSULTA = {"convocatorias", "coordinacion_delegaciones", "super_admin"}

ESTADOS_ENVIADA = {"enviada", "subsanacion", "recibida"}
ESTADOS_TECNICOS = {"recibida", "dictaminada_juridico", "dictaminada_tecnico"}
ESTADOS_COMITE = {"recibida", "dictaminada_juridico", "dictaminada_tecnico", "resuelta", "formalizada", "seguimiento", "cerrada", "archivada"}
ESTADOS_CONSULTA = {"enviada", "subsanacion", "recibida", "dictaminada_juridico", "dictaminada_tecnico", "resuelta", "formalizada"}


def es_beneficiaria(fila) -> bool:
    return fila.resolucion is not None and fila.resolucion.resultado == "aprobada"


def puede_ver(fila, quien: dict) -> bool:
    if quien["clase"] == "solicitante":
        return fila.cuenta_id == quien["id"]
    if quien["puesto"] == "delegacion":
        return fila.delegacion == quien["delegacion"] and fila.estado in ESTADOS_ENVIADA
    if quien["puesto"] == "unidad_juridica":
        return fila.estado in {"recibida", "dictaminada_juridico"}
    if quien["puesto"] == "area_tecnica":
        return fila.estado in ESTADOS_TECNICOS
    if quien["puesto"] == "coordinacion_delegaciones":
        return fila.estado in ESTADOS_ENVIADA | ESTADOS_COMITE
    if quien["puesto"] == "comite" and quien["clase"] == "personal":
        return fila.estado in ESTADOS_COMITE
    if quien["puesto"] == "administracion_finanzas":
        if fila.estado == "formalizada":
            return True
        return fila.estado == "resuelta" and es_beneficiaria(fila)
    if quien["puesto"] == "seguimiento":
        return fila.estado in {"formalizada", "seguimiento", "cerrada", "archivada"}
    if quien["puesto"] in CONSULTA:
        return True if quien["puesto"] == "super_admin" else fila.estado in ESTADOS_CONSULTA
    return False


def puede_editar(fila, quien: dict) -> bool:
    return fila.cuenta_id == quien["id"] and fila.estado in {"borrador", "subsanacion"}


def puede_entregar(fila, quien: dict) -> bool:
    return contrato_en_expediente(fila) and autorizado_pago(fila, quien["puesto"])


def puede_pedido(fila, quien: dict, puesto: str) -> bool:
    if not contrato_en_expediente(fila) or es_navidad(fila):
        return False
    if puesto == "delegacion":
        return fila.delegacion == quien.get("delegacion")
    if puesto == "area_tecnica":
        return True
    return autorizado_pago(fila, puesto)


def alcance_quejas(quien: dict) -> str:
    """Devuelve el alcance de consulta de quejas: propias, todas o vacío."""
    if quien["clase"] == "solicitante":
        return "propias"
    if quien["clase"] == "personal" and quien["puesto"] == "organo_control":
        return "todas"
    return ""
