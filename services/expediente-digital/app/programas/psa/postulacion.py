import re
from decimal import Decimal

from app.general.errores import DatoInvalido
from app.general.requisitos import Documento, Postulacion
from app.general.superficie import numero_superficie


def validar_convenio(datos: dict, tope: Decimal | None) -> None:
    anio = (datos.get("anio_convenio") or "").strip()
    if not re.fullmatch(r"\d{4}", anio) or not 1990 <= int(anio) <= 2100:
        raise DatoInvalido("El año del convenio se escribe con cuatro dígitos")
    if tope is None:
        raise DatoInvalido("Falta el polígono del predio para comparar las superficies")
    for clave, nombre in (("superficie_estatal", "La superficie estatal"), ("superficie_conafor", "La superficie del convenio")):
        numero = numero_superficie(str(datos.get(clave) or "").replace(",", "."))
        if numero is None:
            raise DatoInvalido(f"{nombre} no es un número")
        if numero > tope:
            raise DatoInvalido(f"{nombre} no puede ser mayor que el polígono del predio")


TECNICOS = (
    ('superficie_estatal', 'Superficie a incorporar a la convocatoria estatal (ha)'),
    ('anio_convenio', 'Año de convenio'),
    ('superficie_conafor', 'Superficie CONAFOR (ha)'),
    ('observaciones', 'Observaciones'),
)

POSTULACION = Postulacion(
    tecnicos=TECNICOS,
    nombre="Pago por Servicios Ambientales Hidrológicos",
    campo="superficie_estatal",
    tenencia="Acreditación de la tenencia del predio",
    validar_convenio=validar_convenio,
    # Se muestra como opcional y pendiente de auditoría normativa. No se exige a
    # todos los solicitantes mientras no se acredite la obligación.
    formatos=(
        Documento(
            "certificado_manejo",
            "Certificado de Manejo Forestal",
            "Aplicabilidad por confirmar",
            obligatorio=False,
            pendiente=True,
            clase="pedido",
        ),
    ),
    celdas_501=((1, 0, tuple(clave for clave, _ in TECNICOS)),),
)
