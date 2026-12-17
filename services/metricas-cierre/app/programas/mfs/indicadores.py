from decimal import Decimal

from app.general.indicadores import Registro, texto_hectareas


def _marca(fila: Registro, *claves: str) -> bool:
    return any(clave in fila.marcas for clave in claves)


def indicadores(filas: list[Registro]) -> list[dict]:
    hectareas = sum((fila.superficie for fila in filas), Decimal(0))
    estudios = sum(1 for fila in filas if _marca(fila, "etf_maderable", "etf_no_maderable", "etf_pmf", "etf_uma", "etf_dtu", "etf_informe"))
    cadena = sum(1 for fila in filas if _marca(fila, "fsc_cadena", "fsc_mantenimiento_cadena"))
    return [
        {"nombre": "Superficie bajo manejo", "valor": texto_hectareas(hectareas)},
        {"nombre": "Estudios aprobados", "valor": str(estudios)},
        {"nombre": "Con cadena de custodia", "valor": str(cadena)},
    ]
