from app.general.cotizaciones import (
    Concepto,
    Cotizacion,
    SolicitudCotizacion,
    escalar,
    modalidad,
)
from app.general.ministraciones import BaseCalculo, PoliticaPago, SolicitudPago

ESTABLECIMIENTO = (
    "maderable",
    "navideno",
    "agave",
    "celulosico",
    "dendroenergeticos",
    "follaje",
    "biocombustible",
    "agroforestal",
    "otros",
)


def cotizar(fila: BaseCalculo) -> Cotizacion:
    datos = fila.cantidades
    comercial = 0
    for clave in ESTABLECIMIENTO:
        comercial += datos.get(clave, 0)
    if comercial <= 0:
        comercial = datos.get("comercial", 0)
    mantenimiento = (
        datos.get("mantenimiento_2023", 0)
        + datos.get("mantenimiento_2024", 0)
        + datos.get("mantenimiento_2025", 0)
    )
    navidad = datos.get("superficie_navidad", 0)
    partes = [
        Concepto("Establecimiento", comercial, 10000),
        Concepto("Mantenimiento", mantenimiento, 5000),
    ]
    # ListasVista prorrateaba también la superficie en especie. El pago sin
    # marca publicada solo considera establecimiento y mantenimiento.
    if isinstance(fila, SolicitudCotizacion):
        partes.append(Concepto("Navidad", navidad, 0))
    etiqueta = modalidad(
        [
            ("Establecimiento", any(datos.get(k, 0) > 0 for k in (*ESTABLECIMIENTO, "comercial"))),
            ("Mantenimiento", mantenimiento > 0),
            ("Navidad", bool(navidad)),
        ]
    )
    return escalar(partes, fila.hectareas, "La solicitud no trae hectáreas por concepto.", etiqueta)


def corte(_fila: SolicitudPago) -> tuple[int | None, str]:
    return (
        70,
        "La primera ministración es del 70 % del monto de la lista, por transferencia. El vale de planta se entrega aparte. El concepto III no tiene esta ministración.",
    )


PAGO = PoliticaPago(
    cotizar=cotizar,
    corte=corte,
    espera_informe="La segunda ministración espera el documento de verificación en campo y la marca de seguimiento.",
)
