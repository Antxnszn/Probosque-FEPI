from decimal import Decimal

from app.general.ministraciones import PoliticaPago, SolicitudPago, dato, escalar


def monto(fila: SolicitudPago) -> Decimal | None:
    datos = fila.cantidades
    hectareas = fila.hectareas
    partes = [
        (dato(datos, "modalidad_uno"), Decimal("30000")),
        (dato(datos, "modalidad_dos"), Decimal("14000")),
        (dato(datos, "bosques_agua"), Decimal("3500")),
        (dato(datos, "preservacion_2023") + dato(datos, "preservacion_2024") + dato(datos, "preservacion_2025"), Decimal("3000")),
    ]
    return escalar([(hectareas, cuota) for hectareas, cuota in partes if hectareas > 0], hectareas)


def corte(_fila: SolicitudPago) -> tuple[int | None, str]:
    return 70, "La primera ministración es del 70 % del monto de la lista, por transferencia. El vale de planta se entrega aparte y no es dinero."


PAGO = PoliticaPago(
    monto=monto,
    corte=corte,
    espera_informe="La segunda ministración espera el formato de verificación de conclusión y la marca de seguimiento.",
)
