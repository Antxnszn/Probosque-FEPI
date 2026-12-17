from app.general.cotizaciones import Cotizacion, modalidad
from app.general.ministraciones import BaseCalculo, PoliticaPago, SolicitudPago

CERTIFICACIONES = {
    "fsc_grupal": (600000, "Certificación grupal: la tabla publica $600,000 del grupo."),
    "fsc_cadena": (140000, "Cadena de custodia: $60,000 de acompañamiento y $80,000 de certificación."),
    "fsc_mantenimiento_grupal": (130000, "Mantenimiento grupal: la tabla publica $130,000 del grupo."),
    "fsc_mantenimiento_cadena": (95600, "Mantenimiento de cadena de custodia, $95,600."),
    "fsc_ecosistemicos": (20000, "Servicios ecosistémicos, $20,000."),
}


def cotizar(fila: BaseCalculo) -> Cotizacion:
    datos = fila.marcas
    hectareas = fila.hectareas
    conceptos: list[tuple[int, str]] = []
    maderable = "etf_maderable" in datos
    no_maderable = "etf_no_maderable" in datos or "etf_pmf" in datos
    certificados = [c for clave, c in CERTIFICACIONES.items() if clave in datos]
    etiqueta = modalidad(
        [
            ("Estudio maderable", maderable),
            ("Estudio no maderable", no_maderable),
            ("Documento técnico unificado", "etf_dtu" in datos),
            ("Certificación", bool(certificados)),
        ]
    )
    if "etf_dtu" in datos:
        conceptos.append((175000, "Documento técnico unificado, $175,000."))
    elif "etf_uma" in datos:
        conceptos.append((30000, "Unidad de manejo de vida silvestre, $30,000."))
    elif "etf_informe" in datos and not maderable and not no_maderable:
        conceptos.append((30000, "Informe preventivo, $30,000."))
    elif maderable or no_maderable:
        if hectareas is None:
            return Cotizacion(
                None, "Falta la superficie para ubicar el estudio en la tabla de montos.", etiqueta
            )
        if not maderable:
            conceptos.append((25000, "Estudio no maderable, $25,000."))
        elif hectareas > 95:
            nombre = "Maderable y no maderable" if no_maderable else "Maderable"
            if hectareas > 250:
                monto, rango = (175000 if no_maderable else 165000), "más de 250 ha"
            else:
                monto, rango = (75000 if no_maderable else 65000), "de más de 95 a 250 ha"
            conceptos.append((monto, f"{nombre}, {rango}, ${monto:,}."))
        elif hectareas > 7:
            conceptos.append((30000, "Estudio de más de 7 y hasta 95 ha, $30,000."))
        else:
            return Cotizacion(None, "La tabla de estudios maderables empieza arriba de 7 ha.", etiqueta)
    conceptos.extend(certificados)
    if not conceptos:
        return Cotizacion(None, "La solicitud no trae el concepto de la tabla de montos.", etiqueta)
    return Cotizacion(sum(m for m, _ in conceptos), " ".join(t for _, t in conceptos), etiqueta)


def corte(fila: SolicitudPago) -> tuple[int | None, str]:
    datos = fila.marcas
    certificacion = any(clave in datos for clave in CERTIFICACIONES)
    estudio = any(
        clave in datos
        for clave in ("etf_maderable", "etf_no_maderable", "etf_pmf", "etf_dtu", "etf_uma", "etf_informe")
    )
    if certificacion and not estudio:
        return 50, "La primera ministración de la certificación es del 50 % del monto de la lista."
    if estudio and not certificacion:
        return 70, "La primera ministración de estudios técnicos es del 70 % del monto de la lista."
    return None, "La primera ministración es del 70 % en estudios técnicos y del 50 % en certificación."


PAGO = PoliticaPago(
    cotizar=cotizar,
    corte=corte,
    espera_informe="La segunda ministración espera la bitácora o la solicitud de auditoría, y la marca de seguimiento.",
)
