from decimal import Decimal

from app.general.cotizaciones import Cotizacion, modalidad
from app.general.ministraciones import BaseCalculo, PoliticaPago, SolicitudPago

CUOTA = 2000
MAXIMO = 200


def cotizar(fila: BaseCalculo) -> Cotizacion:
    datos = fila.cantidades
    etiqueta = modalidad(
        [
            ("Reforestación", bool(datos.get("reforestacion"))),
            ("Maderable", bool(datos.get("maderable"))),
            ("Navideña", bool(datos.get("navideno"))),
        ]
    )
    hectareas = fila.hectareas
    if hectareas is None:
        return Cotizacion(
            None, f"Falta la superficie para aplicar la cuota de ${CUOTA:,} por hectárea.", etiqueta
        )
    monto = min(hectareas, MAXIMO) * CUOTA
    if isinstance(fila, SolicitudPago) and hectareas < 1:
        monto = 0
    limite = f", hasta el máximo de {MAXIMO} ha" if hectareas > MAXIMO else ""
    return Cotizacion(monto, f"Cuota publicada de ${CUOTA:,} por hectárea{limite}.", etiqueta)


def pago_unico(hectareas: Decimal) -> bool:
    return hectareas <= 5


def corte(fila: SolicitudPago) -> tuple[int | None, str]:
    hectareas = fila.hectareas
    if hectareas is None:
        return None, "Falta la superficie asignada para separar el primer pago."
    if not pago_unico(hectareas):
        return (
            70,
            "La superficie asignada es mayor a 5 ha. El primer pago es del 70 % del monto de la lista y el resto queda después del cumplimiento.",
        )
    return 100, "La superficie asignada es de hasta 5 ha. El pago es del 100 % del monto de la lista."


PAGO = PoliticaPago(
    cotizar=cotizar,
    corte=corte,
    espera_informe="La segunda ministración espera el FO-PB-509-A o una minuta de verificación, y la marca de seguimiento.",
)
