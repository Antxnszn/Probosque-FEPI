from app.general.cotizaciones import Concepto, Cotizacion, escalar, modalidad
from app.general.ministraciones import BaseCalculo, PoliticaPago, SolicitudPago


def cotizar(fila: BaseCalculo) -> Cotizacion:
    datos = fila.cantidades
    preservacion = (
        datos.get("preservacion_2023", 0)
        + datos.get("preservacion_2024", 0)
        + datos.get("preservacion_2025", 0)
    )
    partes = [
        Concepto("Modalidad uno", datos.get("modalidad_uno", 0), 30000),
        Concepto("Modalidad dos", datos.get("modalidad_dos", 0), 14000),
        Concepto("Bosques de agua", datos.get("bosques_agua", 0), 3500),
        Concepto("Preservación", preservacion, 3000),
    ]
    etiqueta = modalidad(
        [(p.nombre, bool(p.superficie)) for p in partes[:3]] + [("Preservación", preservacion > 0)]
    )
    return escalar(partes, fila.hectareas, "La solicitud no trae hectáreas por modalidad.", etiqueta)


def corte(_fila: SolicitudPago) -> tuple[int | None, str]:
    return (
        70,
        "La primera ministración es del 70 % del monto de la lista, por transferencia. El vale de planta se entrega aparte y no es dinero.",
    )


PAGO = PoliticaPago(
    cotizar=cotizar,
    corte=corte,
    espera_informe="La segunda ministración espera el formato de verificación de conclusión y la marca de seguimiento.",
)
