"""Decisiones de ministración a partir de una proyección del expediente y su marca de lista."""

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal, ROUND_HALF_UP


@dataclass(frozen=True)
class SolicitudPago:
    referencia: int
    programa: str
    hectareas: Decimal | None
    publicado: int | None
    cantidades: dict[str, Decimal]
    marcas: list[str]
    tiene_certificado: bool
    cuenca_alta: Decimal | None
    cuenca_media: Decimal | None
    proporcional: bool
    acreditada: Decimal | None
    incumplimiento: bool
    primero_avisado: bool
    informe_listo: bool


@dataclass(frozen=True)
class PoliticaPago:
    monto: Callable[[SolicitudPago], Decimal | None]
    corte: Callable[[SolicitudPago], tuple[int | None, str]]
    espera_informe: str


def dinero(numero: Decimal) -> Decimal:
    return numero.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def dato(datos: dict[str, Decimal], clave: str) -> Decimal:
    return datos.get(clave, Decimal(0))


def escalar(partes: list[tuple[Decimal, Decimal]], tope: Decimal | None) -> Decimal | None:
    suma = sum((hectareas for hectareas, _cuota in partes), Decimal(0))
    if suma <= 0:
        return None
    factor = tope / suma if tope is not None and tope < suma else Decimal(1)
    return dinero(sum((hectareas * factor * cuota for hectareas, cuota in partes), Decimal(0)))


def monto_segunda(fila: SolicitudPago, monto: Decimal, inicial: Decimal) -> Decimal:
    if not fila.proporcional or fila.acreditada is None or fila.hectareas is None or fila.hectareas <= 0:
        return (monto - inicial).quantize(Decimal("0.01"))
    hecho = fila.acreditada / fila.hectareas
    corresponde = (monto * hecho).quantize(Decimal("0.01"))
    resto = corresponde - inicial
    return resto if resto > 0 else Decimal("0.00")


def paso_segunda(fila: SolicitudPago, politica: PoliticaPago, resto: Decimal) -> tuple[str, str]:
    if fila.incumplimiento:
        return "reintegro", "La segunda ministración no se pide. El caso está en reintegro."
    if not fila.primero_avisado:
        return "espera_primero", "La segunda ministración espera el aviso del primer pago."
    if not fila.informe_listo:
        return "espera_informe", politica.espera_informe
    if fila.proporcional and resto <= 0:
        return "cubierta", "La parte proporcional ya quedó cubierta con la primera ministración."
    return "sin_oficio", ""


def plan(fila: SolicitudPago, politica: PoliticaPago) -> dict:
    monto = dinero(Decimal(fila.publicado)) if fila.publicado is not None else politica.monto(fila)
    porcentaje, texto = politica.corte(fila)
    inicial = segunda = None
    estado, motivo = "", ""
    if monto is not None and porcentaje is not None:
        inicial = dinero(monto * Decimal(porcentaje) / Decimal(100))
        if porcentaje < 100:
            segunda = monto_segunda(fila, monto, inicial)
            estado, motivo = paso_segunda(fila, politica, segunda)
    return {
        "referencia": fila.referencia, "monto": monto, "porcentaje": porcentaje,
        "inicial": inicial, "segunda": segunda, "estado_segunda": estado,
        "motivo": motivo, "texto": texto, "requiere_segunda": segunda is not None and segunda > 0,
    }
