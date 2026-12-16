from app.general.cotizaciones import Cotizacion
from app.general.ministraciones import BaseCalculo, PoliticaPago, SolicitudPago

# Cada par conserva cuota por hectárea y máximo pagable del cálculo anterior.
CUENCAS = {
    "Cuenca alta": {False: (3500, 400), True: (3600, 450)},
    "Cuenca media o baja": {False: (1500, 300), True: (1700, 300)},
}


def cotizar(fila: BaseCalculo) -> Cotizacion:
    alta, media = fila.cuenca_alta, fila.cuenca_media
    if alta is not None and alta > 50:
        nombre = "Cuenca alta"
    elif media is not None and media > 50:
        nombre = "Cuenca media o baja"
    else:
        return Cotizacion(
            None,
            "Falta la cuenca de la visita para elegir entre $3,500, $3,600, $1,500 y $1,700 por hectárea.",
        )
    if fila.hectareas is None:
        return Cotizacion(None, "Falta la superficie para aplicar la cuota de la cuenca.")
    cuota, maximo = CUENCAS[nombre][fila.tiene_certificado]
    certificado = " con certificado" if fila.tiene_certificado else ""
    return Cotizacion(min(fila.hectareas, maximo) * cuota, f"{nombre}{certificado}: ${cuota:,} por hectárea.")


def corte(_fila: SolicitudPago) -> tuple[int | None, str]:
    return (
        70,
        "El cheque nominativo es del 70 % del monto de la lista. El cobro tiene tres meses. No se pide CLABE.",
    )


PAGO = PoliticaPago(
    cotizar=cotizar,
    corte=corte,
    espera_informe="La segunda ministración espera el informe con la comprobación de gastos, una minuta de verificación y la marca de seguimiento.",
)
