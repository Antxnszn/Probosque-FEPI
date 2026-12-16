from decimal import Decimal

from app.general.ministraciones import PoliticaPago, SolicitudPago, dato, escalar


def monto(fila: SolicitudPago) -> Decimal | None:
    datos = fila.cantidades
    hectareas = fila.hectareas
    comercial = sum((dato(datos, clave) for clave in ("maderable", "navideno", "agave", "celulosico", "dendroenergeticos", "follaje", "biocombustible", "agroforestal", "otros")), Decimal(0))
    if comercial <= 0:
        comercial = dato(datos, "comercial")
    partes = [
        (comercial, Decimal("10000")),
        (dato(datos, "mantenimiento_2023") + dato(datos, "mantenimiento_2024") + dato(datos, "mantenimiento_2025"), Decimal("5000")),
    ]
    return escalar([(hectareas, cuota) for hectareas, cuota in partes if hectareas > 0], hectareas)


def corte(_fila: SolicitudPago) -> tuple[int | None, str]:
    return 70, "La primera ministración es del 70 % del monto de la lista, por transferencia. El vale de planta se entrega aparte. El concepto III no tiene esta ministración."


PAGO = PoliticaPago(
    monto=monto,
    corte=corte,
    espera_informe="La segunda ministración espera el documento de verificación en campo y la marca de seguimiento.",
)
