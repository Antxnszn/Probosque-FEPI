from decimal import Decimal

from app.general.requisitos import Documento, Postulacion, positivo

MINIMO_PREDIO = Decimal("0.5")
MINIMO_POLIGONO = Decimal("0.25")
ERROR_POLIGONO = "En Restauración un polígono no puede ser menor de 0.25 ha"


def documentos(datos: dict) -> tuple[Documento, ...]:
    primera = positivo(datos, "modalidad_uno")
    if primera or positivo(datos, "modalidad_dos"):
        return (Documento("proyecto_tecnico", "Proyecto técnico de restauración forestal integral",
                          "Modalidad de restauración integral", obligatorio=primera, pendiente=not primera),)
    return ()


def limite(predio: Decimal | None, comprobada: Decimal | None) -> str | None:
    if predio is not None and predio < MINIMO_PREDIO:
        return "Restauración pide un predio de al menos 0.5 ha"
    if comprobada is not None and comprobada < MINIMO_POLIGONO:
        return ERROR_POLIGONO
    return None


TECNICOS = (
    ('superficie_total', 'Superficie total a incorporar (ha)'),
    ('modalidad_uno', 'Restauración Forestal Integral, modalidad uno (ha)'),
    ('modalidad_dos', 'Modalidad dos (ha)'),
    ('bosques_agua', 'Bosques de Agua (ha)'),
    ('preservacion_2023', 'Preservación 2023 (ha)'),
    ('preservacion_2024', 'Preservación 2024 (ha)'),
    ('preservacion_2025', 'Preservación 2025 (ha)'),
)

POSTULACION = Postulacion(
    tecnicos=TECNICOS,
    nombre="Restauración Hidrológico-Forestal",
    campo="superficie_total",
    admite_previos=True,
    adicionales=documentos,
    limitar=limite,
    celdas_501=((2, 1, ("superficie_total",)), (3, 0, tuple(clave for clave, _ in TECNICOS[1:]))),
)
