from decimal import Decimal

from app.general.errores import DatoInvalido
from app.general.requisitos import Documento, Postulacion, positivo
from app.general.superficie import numero_superficie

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

CONCEPTOS = (
    ("modalidad_uno", "La modalidad uno"),
    ("modalidad_dos", "La modalidad dos"),
    ("bosques_agua", "Bosques de Agua"),
    ("preservacion_2023", "La preservación 2023"),
    ("preservacion_2024", "La preservación 2024"),
    ("preservacion_2025", "La preservación 2025"),
)


def validar_conceptos(datos: dict) -> None:
    """Cada hectárea entra en un solo concepto y la suma no pasa de la superficie a incorporar."""
    total = numero_superficie(str(datos.get("superficie_total") or "").replace(",", "."))
    if total is None:
        raise DatoInvalido("La superficie a incorporar tiene que ser un número de 0 en adelante")
    suma = Decimal(0)
    for clave, nombre in CONCEPTOS:
        texto = str(datos.get(clave) or "").strip().replace(",", ".")
        if not texto:
            continue
        numero = numero_superficie(texto)
        if numero is None:
            raise DatoInvalido(f"{nombre} tiene que ser un número de 0 en adelante")
        if numero > total:
            raise DatoInvalido(f"{nombre} no puede ser mayor que la superficie a incorporar")
        suma += numero
    if suma == 0:
        raise DatoInvalido("Indica las hectáreas de al menos un concepto")
    if suma > total:
        raise DatoInvalido(
            "La suma de modalidad uno, modalidad dos, Bosques de Agua y las preservaciones "
            "no puede ser mayor que la superficie a incorporar. Cada hectárea entra en un solo concepto"
        )


POSTULACION = Postulacion(
    tecnicos=TECNICOS,
    nombre="Restauración Hidrológico-Forestal",
    campo="superficie_total",
    admite_previos=True,
    adicionales=documentos,
    limitar=limite,
    validar_datos=validar_conceptos,
    celdas_501=((2, 1, ("superficie_total",)), (3, 0, tuple(clave for clave, _ in TECNICOS[1:]))),
)
