from decimal import Decimal

from app.general.ministraciones import PoliticaPago, SolicitudPago, dinero


def monto(fila: SolicitudPago) -> Decimal | None:
    hectareas = fila.hectareas
    if hectareas is None:
        return None
    if hectareas < 1:
        return Decimal("0.00")
    return dinero(min(hectareas, Decimal("200")) * Decimal("2000"))


def pago_unico(hectareas: Decimal) -> bool:
    return hectareas <= 5


def corte(fila: SolicitudPago) -> tuple[int | None, str]:
    hectareas = fila.hectareas
    if hectareas is None:
        return None, "Falta la superficie asignada para separar el primer pago."
    if not pago_unico(hectareas):
        return 70, "La superficie asignada es mayor a 5 ha. El primer pago es del 70 % del monto de la lista y el resto queda después del cumplimiento."
    return 100, "La superficie asignada es de hasta 5 ha. El pago es del 100 % del monto de la lista."


PAGO = PoliticaPago(
    monto=monto,
    corte=corte,
    espera_informe="La segunda ministración espera el FO-PB-509-A o una minuta de verificación, y la marca de seguimiento.",
)
