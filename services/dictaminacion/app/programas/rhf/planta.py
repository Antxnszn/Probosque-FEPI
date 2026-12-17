"""Rango de planta del diagnóstico. La delegación no escribe la cantidad."""

from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from app.general.parametros import Contexto, Parametro, fila, pendiente

CONCEPTOS = (
    ("modalidad_dos", "Modalidad dos", None),
    ("bosques_agua", "Bosques de Agua", None),
    ("preservacion_2023", "Preservación 2023", "2023"),
    ("preservacion_2024", "Preservación 2024", "2024"),
    ("preservacion_2025", "Preservación 2025", "2025"),
)
SIN_RANGO = "Sin rango publicado"
GACETA_CALIDA = "La Gaceta no separa el mínimo y el máximo de la zona cálida"


def _decimal(valor: str | None) -> Decimal | None:
    texto = str(valor or "").strip().replace(",", ".")
    if not texto:
        return None
    try:
        numero = Decimal(texto)
    except InvalidOperation:
        return None
    if not numero.is_finite():
        return None
    return numero


def _hectareas(ctx: Contexto, clave: str) -> Decimal | None:
    numero = _decimal(ctx.declaracion.get(clave))
    if numero is None or numero <= 0:
        return None
    return numero


def _zona(ctx: Contexto, anio: str | None) -> str:
    if anio:
        return str(ctx.medicion.get(f"rhf_{anio}_zona") or "").strip()
    return str(ctx.medicion.get("zona_climatica") or "").strip()


def _banda(cobertura: Decimal) -> tuple[int, int] | None:
    """De 0 a 30: 600 a 800. De 31 a 49: 250 a 400. Entre 30 y 31 la tabla no publica fila."""
    if cobertura < 0 or cobertura > 49:
        return None
    if cobertura <= 30:
        return (600, 800)
    if cobertura >= 31:
        return (250, 400)
    return None


def _plantas(hectareas: Decimal, por_hectarea: int) -> int:
    return int((hectareas * por_hectarea).to_integral_value(rounding=ROUND_HALF_UP))


def _texto(cantidad: int) -> str:
    return f"{cantidad:,}"


def _rango(minimo: int, maximo: int) -> str:
    return f"{_texto(minimo)} a {_texto(maximo)} plantas"


def filas_planta(ctx: Contexto) -> list[Parametro]:
    """Una fila por concepto que entrega planta, y el total solo cuando todos tienen rango."""
    cobertura = _decimal(ctx.medicion.get("cobertura_copa"))
    conceptos = [(clave, nombre, anio, hectareas) for clave, nombre, anio in CONCEPTOS if (hectareas := _hectareas(ctx, clave))]
    if not conceptos:
        return []
    filas: list[Parametro] = []
    totales: list[tuple[int, int]] = []
    for clave, nombre, anio, hectareas in conceptos:
        titulo = f"Planta de {nombre} ({_texto_ha(hectareas)})"
        zona = _zona(ctx, anio)
        if cobertura is None:
            filas.append(pendiente(titulo, "Sale de la cobertura arbórea y de la zona climática"))
            continue
        if zona not in ("templada", "calida"):
            filas.append(pendiente(titulo, "Falta la zona climática de este concepto"))
            continue
        if zona == "calida":
            filas.append(fila(titulo, "Zona cálida", GACETA_CALIDA, "no_aplica", SIN_RANGO))
            continue
        if cobertura > 49:
            filas.append(fila(titulo, f"{_texto_numero(cobertura)} % de cobertura", "La tabla de planta llega hasta 49 %", "no_aplica", SIN_RANGO))
            continue
        banda = _banda(cobertura)
        if banda is None:
            filas.append(fila(titulo, f"{_texto_numero(cobertura)} % de cobertura", "La tabla no publica el tramo entre 30 y 31 %", "no_aplica", SIN_RANGO))
            continue
        minimo, maximo = banda
        inferior, superior = _plantas(hectareas, minimo), _plantas(hectareas, maximo)
        totales.append((inferior, superior))
        umbral = f"Zona templada, de {minimo} a {maximo} plantas por hectárea"
        filas.append(fila(titulo, _rango(inferior, superior), umbral, "registra"))
    if totales and len(totales) == len(conceptos):
        filas.append(fila(
            "Planta del predio",
            _rango(sum(par[0] for par in totales), sum(par[1] for par in totales)),
            "Suma de los conceptos que entregan planta. No es el vale",
            "registra",
        ))
    return filas


def _texto_numero(numero: Decimal) -> str:
    return f"{numero:.4f}".rstrip("0").rstrip(".") or "0"


def _texto_ha(numero: Decimal) -> str:
    return f"{_texto_numero(numero)} ha"
