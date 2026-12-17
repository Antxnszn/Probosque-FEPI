from decimal import Decimal

from app.general.indicadores import Registro, texto_hectareas


def _suma_conteo(filas: list[Registro], clave: str) -> str:
    total = 0
    hubo = False
    for fila in filas:
        datos = fila.ultima(clave)
        if datos.get(clave) in (None, ""):
            continue
        try:
            total += int(Decimal(str(datos[clave])))
        except Exception:
            continue
        hubo = True
    return f"{total:,}" if hubo else "Sin conteo"


def indicadores(filas: list[Registro]) -> list[dict]:
    hectareas = sum((fila.superficie for fila in filas), Decimal(0))
    return [
        {"nombre": "Hectáreas restauradas", "valor": texto_hectareas(hectareas)},
        {"nombre": "Plantas vistas", "valor": _suma_conteo(filas, "plantas_vistas")},
        {"nombre": "Obras de suelo vistas", "valor": _suma_conteo(filas, "obras_suelo")},
        {"nombre": "Personas beneficiarias", "valor": str(len(filas))},
    ]
