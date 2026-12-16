from decimal import Decimal

from app.general.ministraciones import PoliticaPago, SolicitudPago, dinero


def monto(fila: SolicitudPago) -> Decimal | None:
    datos = fila.marcas
    hectareas = fila.hectareas
    conceptos: list[Decimal] = []
    maderable = "etf_maderable" in datos
    no_maderable = "etf_no_maderable" in datos or "etf_pmf" in datos
    if "etf_dtu" in datos:
        conceptos.append(Decimal("175000"))
    elif "etf_uma" in datos:
        conceptos.append(Decimal("30000"))
    elif "etf_informe" in datos and not maderable and not no_maderable:
        conceptos.append(Decimal("30000"))
    elif maderable or no_maderable:
        if hectareas is None:
            return None
        if not maderable and no_maderable:
            conceptos.append(Decimal("25000"))
        elif hectareas > 250:
            conceptos.append(Decimal("175000") if no_maderable else Decimal("165000"))
        elif hectareas > 95:
            conceptos.append(Decimal("75000") if no_maderable else Decimal("65000"))
        elif hectareas > 7:
            conceptos.append(Decimal("30000"))
        else:
            return None
    if "fsc_grupal" in datos:
        conceptos.append(Decimal("600000"))
    if "fsc_cadena" in datos:
        conceptos.append(Decimal("140000"))
    if "fsc_mantenimiento_grupal" in datos:
        conceptos.append(Decimal("130000"))
    if "fsc_mantenimiento_cadena" in datos:
        conceptos.append(Decimal("95600"))
    if "fsc_ecosistemicos" in datos:
        conceptos.append(Decimal("20000"))
    if not conceptos:
        return None
    return dinero(sum(conceptos, Decimal(0)))


def corte(fila: SolicitudPago) -> tuple[int | None, str]:
    datos = fila.marcas
    certificacion = any(clave in datos for clave in ("fsc_grupal", "fsc_cadena", "fsc_mantenimiento_grupal", "fsc_mantenimiento_cadena", "fsc_ecosistemicos"))
    estudio = any(clave in datos for clave in ("etf_maderable", "etf_no_maderable", "etf_pmf", "etf_dtu", "etf_uma", "etf_informe"))
    if certificacion and not estudio:
        return 50, "La primera ministración de la certificación es del 50 % del monto de la lista."
    if estudio and not certificacion:
        return 70, "La primera ministración de estudios técnicos es del 70 % del monto de la lista."
    return None, "La primera ministración es del 70 % en estudios técnicos y del 50 % en certificación."


PAGO = PoliticaPago(
    monto=monto,
    corte=corte,
    espera_informe="La segunda ministración espera la bitácora o la solicitud de auditoría, y la marca de seguimiento.",
)
