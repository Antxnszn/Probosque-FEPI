from decimal import Decimal

from app.general.requisitos import Documento, Postulacion, positivo


def documentos(datos: dict) -> tuple[Documento, ...]:
    if positivo(datos, "maderable") or positivo(datos, "navideno"):
        return (Documento("registro_plantacion", "Registro de plantación", "Plantación comercial",
                          obligatorio=False, pendiente=True),)
    return ()


def limite(_predio: Decimal | None, comprobada: Decimal | None) -> str | None:
    if comprobada is not None and not 1 <= comprobada <= 200:
        return "Capturando Carbono admite de 1 a 200 ha"
    return None


TECNICOS = (
    ('superficie_total', 'Superficie total a incorporar (ha)'),
    ('maderable', 'Plantación forestal comercial maderable (ha)'),
    ('navideno', 'Navideña (ha)'),
    ('reforestacion', 'Reforestación (ha)'),
)

POSTULACION = Postulacion(
    tecnicos=TECNICOS,
    nombre="Capturando Carbono",
    campo="superficie_total",
    tenencia="Tenencia: carpeta básica, PHINA, ADDATE, escritura, título o constancia municipal",
    limitar=limite,
    adicionales=documentos,
    formatos=(
        Documento("fo_pb_501_llenado", "FO-PB-501. Solicitud única", "El sistema lo llena al enviar", obligatorio=False),
        Documento("fo_pb_502_llenado", "FO-PB-502", "El sistema lo llena al enviar", obligatorio=False),
    ),
    celdas_501=((6, 0, tuple(clave for clave, _ in TECNICOS)),),
)
