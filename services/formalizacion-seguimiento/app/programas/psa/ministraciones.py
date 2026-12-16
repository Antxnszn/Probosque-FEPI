from decimal import Decimal

from app.general.ministraciones import PoliticaPago, SolicitudPago, dinero


def monto(fila: SolicitudPago) -> Decimal | None:
    hectareas = fila.hectareas
    alta, media = fila.cuenca_alta, fila.cuenca_media
    alta_domina = alta is not None and alta > 50
    media_domina = not alta_domina and media is not None and media > 50
    if hectareas is None or not (alta_domina or media_domina):
        return None
    if alta_domina:
        cuota = Decimal("3600") if fila.tiene_certificado else Decimal("3500")
        maximo = Decimal("450") if fila.tiene_certificado else Decimal("400")
    else:
        cuota = Decimal("1700") if fila.tiene_certificado else Decimal("1500")
        maximo = Decimal("300")
    return dinero(min(hectareas, maximo) * cuota)


def corte(_fila: SolicitudPago) -> tuple[int | None, str]:
    return 70, "El cheque nominativo es del 70 % del monto de la lista. El cobro tiene tres meses. No se pide CLABE."


PAGO = PoliticaPago(
    monto=monto,
    corte=corte,
    espera_informe="La segunda ministración espera el informe con la comprobación de gastos, una minuta de verificación y la marca de seguimiento.",
)
