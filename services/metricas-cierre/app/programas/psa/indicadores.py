from decimal import Decimal

from app.general.indicadores import Registro, dinero, numero, texto_cantidad, texto_hectareas


def volumen_m3(superficie_ha: Decimal, cuenca_alta, lluvia, infiltracion, pendiente) -> float | None:
    """Metros cúbicos. La lámina es la lluvia reducida por la pendiente, tope una hora de infiltración."""
    if cuenca_alta in (None, "") or lluvia in (None, "") or infiltracion in (None, "") or pendiente in (None, ""):
        return None
    cuenca = numero(cuenca_alta)
    agua = numero(lluvia)
    suelo = numero(infiltracion)
    slope = min(numero(pendiente), 100.0)
    if cuenca <= 0 or agua < 0 or suelo < 0:
        return None
    hectareas = float(superficie_ha) * cuenca / 100.0
    if hectareas <= 0:
        return None
    lamina = min(agua * (1.0 - slope / 100.0), suelo)
    return hectareas * 10.0 * lamina


def _volumen(filas: list[Registro]) -> str:
    total = 0.0
    hubo = False
    for fila in filas:
        inicial = fila.inicial
        reciente = fila.ultima("lluvia", "infiltracion", "pendiente")
        lluvia = reciente.get("lluvia", inicial.get("lluvia"))
        infiltracion = reciente.get("infiltracion", inicial.get("infiltracion"))
        pendiente = reciente.get("pendiente", inicial.get("pendiente"))
        cuenca = reciente.get("cuenca_alta", inicial.get("cuenca_alta"))
        if all(valor in (None, "") for valor in (lluvia, infiltracion, pendiente)):
            continue
        cifra = volumen_m3(fila.superficie, cuenca, lluvia, infiltracion, pendiente)
        if cifra is None:
            continue
        hubo = True
        total += cifra
    if not hubo:
        return "Sin lectura"
    return texto_cantidad(total, "m³")


def indicadores(filas: list[Registro]) -> list[dict]:
    hectareas = sum((fila.superficie for fila in filas), Decimal(0))
    monto = sum((fila.monto for fila in filas), Decimal(0))
    return [
        {"nombre": "Hectáreas con recarga protegida", "valor": texto_hectareas(hectareas)},
        {"nombre": "Volumen potencial infiltrado", "valor": _volumen(filas)},
        {"nombre": "Inversión ejercida", "valor": dinero(monto)},
    ]
