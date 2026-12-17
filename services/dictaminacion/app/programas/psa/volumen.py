"""Estimación del volumen infiltrado. No es una fórmula publicada en la Gaceta."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from app.general.parametros import Contexto, Parametro, fila, pendiente


def _decimal(valor) -> Decimal | None:
    texto = str(valor or "").strip().replace(",", ".")
    if not texto:
        return None
    try:
        numero = Decimal(texto)
    except InvalidOperation:
        return None
    if not numero.is_finite() or numero < 0:
        return None
    return numero


def _texto(numero: Decimal) -> str:
    cuantia = numero.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return f"{cuantia:,.2f}".rstrip("0").rstrip(".")


def estimar(superficie, cuenca_alta, lluvia, infiltracion, pendiente) -> tuple[Decimal, Decimal, Decimal] | None:
    """Hectáreas de cuenca alta, lámina en mm y metros cúbicos."""
    area = _decimal(superficie)
    cuenca = _decimal(cuenca_alta)
    agua = _decimal(lluvia)
    suelo = _decimal(infiltracion)
    slope = _decimal(pendiente)
    if None in (area, cuenca, agua, suelo, slope) or area <= 0 or cuenca <= 0 or slope > 100:
        return None
    hectareas = area * cuenca / Decimal(100)
    if hectareas <= 0:
        return None
    lamina = min(agua * (1 - slope / Decimal(100)), suelo)
    if lamina < 0:
        return None
    return hectareas, lamina, hectareas * Decimal(10) * lamina


def fila_volumen(ctx: Contexto) -> Parametro:
    umbral = (
        "Estimación: hectáreas de cuenca alta por 10 por la lámina. "
        "La lámina es la lluvia reducida por la pendiente y no pasa de la infiltración en una hora. No es umbral"
    )
    visita = ctx.medicion
    if any(not str(visita.get(clave) or "").strip() for clave in ("cuenca_alta", "lluvia", "infiltracion", "pendiente")):
        return pendiente("Volumen potencial infiltrado", umbral)
    alta = _decimal(visita.get("cuenca_alta"))
    media = _decimal(visita.get("cuenca_media"))
    if alta is not None and media is not None and alta + media > 100:
        return fila("Volumen potencial infiltrado", "No se calcula", "Las dos partes de la cuenca pasan de 100 %", "no_aplica", "Sin cálculo")
    if alta == 0:
        return fila("Volumen potencial infiltrado", "Sin cuenca alta", "La cuenta usa solo la cuenca alta", "no_aplica", "Sin volumen")
    cuenta = estimar(ctx.declaracion.get("superficie_estatal"), alta, visita.get("lluvia"), visita.get("infiltracion"), visita.get("pendiente"))
    if cuenta is None:
        return pendiente("Volumen potencial infiltrado", umbral)
    hectareas, lamina, metros = cuenta
    return fila("Volumen potencial infiltrado", f"{_texto(metros)} m³", f"{_texto(hectareas)} ha de cuenca alta y lámina de {_texto(lamina)} mm. {umbral}", "registra")
