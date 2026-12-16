"""Catálogo de documentos que admite la solicitud del expediente."""

from app.general.errores import DatoInvalido

CLASES_SOLICITUD = {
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
}


def validar_clase(clase: str) -> None:
    if clase not in CLASES_SOLICITUD:
        raise DatoInvalido("Ese documento no forma parte de la solicitud")
