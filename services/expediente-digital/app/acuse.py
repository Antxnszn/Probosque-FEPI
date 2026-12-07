"""Acuse en PDF del envío de una solicitud. No es el folio de la delegación."""

from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from app.geometria import carpeta_solicitud
from app.modelos import DocumentoSolicitud, Solicitud

MEXICO = timezone(timedelta(hours=-6))
PROGRAMAS = {
    "CC": "Capturando Carbono",
    "PSA": "Pago por Servicios Ambientales Hidrológicos",
    "RHF": "Restauración Hidrológico-Forestal",
    "PS": "Plantaciones Sustentables",
    "MFS": "Manejo Forestal Sustentable",
}


def momento_local(valor: datetime) -> datetime:
    if valor.tzinfo is None:
        valor = valor.replace(tzinfo=timezone.utc)
    return valor.astimezone(MEXICO)


def texto_fecha(valor: datetime | None) -> str:
    if valor is None:
        return ""
    return momento_local(valor).strftime("%d/%m/%Y %H:%M")


def asignar_prefolio(fila: Solicitud, cuando: datetime) -> None:
    if not fila.prefolio:
        fila.prefolio = f"PRE-{momento_local(cuando).year}-{fila.id:04d}"
    fila.entregado_en = cuando


def escribir_acuse(db: Session, fila: Solicitud) -> None:
    for documento in list(fila.documentos):
        if documento.clase == "acuse":
            db.delete(documento)
    db.flush()
    contenido = _pdf(_lineas(fila))
    relativo = f"acuse-{fila.id}.pdf"
    (carpeta_solicitud(fila.id) / relativo).write_bytes(contenido)
    db.add(
        DocumentoSolicitud(
            solicitud_id=fila.id,
            clase="acuse",
            nombre=f"Acuse {fila.prefolio}.pdf",
            ruta=relativo,
        )
    )


def escribir_acuse_recepcion(db: Session, fila: Solicitud) -> None:
    for documento in list(fila.documentos):
        if documento.clase == "acuse_recepcion":
            db.delete(documento)
    db.flush()
    contenido = _pdf(_lineas_recepcion(fila))
    relativo = f"acuse-recepcion-{fila.id}.pdf"
    (carpeta_solicitud(fila.id) / relativo).write_bytes(contenido)
    db.add(
        DocumentoSolicitud(
            solicitud_id=fila.id,
            clase="acuse_recepcion",
            titulo="Acuse de recepción",
            nombre=f"Acuse recepcion {fila.folio}.pdf",
            ruta=relativo,
        )
    )


def completar_acuse(db: Session, fila: Solicitud) -> bool:
    if fila.estado == "borrador":
        return False
    cambio = False
    cuando = fila.entregado_en or fila.modificado_en or fila.creado_en or datetime.utcnow()
    if not fila.prefolio:
        asignar_prefolio(fila, cuando)
        cambio = True
    if fila.entregado_en is None:
        fila.entregado_en = cuando
        cambio = True
    if not any(documento.clase == "acuse" for documento in fila.documentos):
        escribir_acuse(db, fila)
        cambio = True
    return cambio


def _lineas(fila: Solicitud) -> list[tuple[int, str]]:
    programa = PROGRAMAS.get(fila.programa, fila.programa)
    return [
        (18, "PROBOSQUE"),
        (14, "Acuse de envío de la solicitud"),
        (11, "Este documento registra la fecha y la hora en que se envió la solicitud."),
        (11, "El prefolio da seguimiento a este envío. No es el folio que asigna la delegación."),
        (12, ""),
        (12, f"Prefolio: {fila.prefolio}"),
        (12, f"Fecha y hora: {texto_fecha(fila.entregado_en)}"),
        (12, f"Solicitante: {_corto(fila.nombre_solicitante)}"),
        (12, f"Predio: {_corto(fila.nombre_predio)}"),
        (12, f"Municipio: {_corto(fila.municipio)}"),
        (12, f"Delegación: {_corto(fila.delegacion)}"),
        (12, f"Programa: {_corto(programa)}"),
    ]


def _lineas_recepcion(fila: Solicitud) -> list[tuple[int, str]]:
    programa = PROGRAMAS.get(fila.programa, fila.programa)
    observaciones = (fila.observaciones or "").strip()
    return [
        (18, "PROBOSQUE"),
        (14, "Acuse de recepción"),
        (11, "Este documento registra que la delegación recibió la solicitud."),
        (12, ""),
        (12, f"Folio: {fila.folio}"),
        (12, f"Prefolio: {fila.prefolio}"),
        (12, f"Fecha de recepción: {_dia(fila.fecha_recepcion)}"),
        (12, f"Recibió: {_corto(fila.quien_recibio)}"),
        (12, f"Predio: {_corto(fila.nombre_predio)}"),
        (12, f"Municipio: {_corto(fila.municipio)}"),
        (12, f"Delegación: {_corto(fila.delegacion)}"),
        (12, f"Programa: {_corto(programa)}"),
        (12, f"Lugar de la visita: {_corto(fila.lugar_visita)}"),
        (12, f"Fecha de la visita: {_dia(fila.fecha_visita)}"),
        (12, f"Observaciones: {_corto(observaciones) if observaciones else 'Sin observaciones'}"),
    ]


def _dia(valor) -> str:
    if valor is None:
        return "-"
    return valor.strftime("%d/%m/%Y")


def _corto(texto: str) -> str:
    limpio = " ".join((texto or "").split())
    return (limpio[:90] + "...") if len(limpio) > 90 else (limpio or "-")


def pdf_de_lineas(lineas: list[tuple[int, str]]) -> bytes:
    paginas: list[list[tuple[int, str]]] = []
    actual: list[tuple[int, str]] = []
    y = 740
    for tamano, texto in lineas:
        alto = 14 if not texto else tamano + 8
        if actual and y - alto < 56:
            paginas.append(actual)
            actual = []
            y = 740
        actual.append((tamano, texto))
        y -= alto
    if actual:
        paginas.append(actual)
    return _pdf_varias(paginas or [[(12, "Sin contenido")]])


def _pdf(lineas: list[tuple[int, str]]) -> bytes:
    y = 740
    comandos = ["BT"]
    for tamano, texto in lineas:
        if not texto:
            y -= 16
            continue
        comandos.append(f"/F1 {tamano} Tf")
        comandos.append(f"1 0 0 1 56 {y} Tm")
        comandos.append(f"({_escapar(texto)}) Tj")
        y -= tamano + 12
    comandos.append("ET")
    flujo = "\n".join(comandos).encode("latin-1", errors="replace")
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length %d >>\nstream\n" % len(flujo) + flujo + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>",
    ]
    salida = bytearray(b"%PDF-1.4\n")
    offsets = []
    for indice, objeto in enumerate(objetos, start=1):
        offsets.append(len(salida))
        salida.extend(f"{indice} 0 obj\n".encode())
        salida.extend(objeto)
        salida.extend(b"\nendobj\n")
    inicio = len(salida)
    salida.extend(f"xref\n0 {len(objetos) + 1}\n".encode())
    salida.extend(b"0000000000 65535 f \n")
    for offset in offsets:
        salida.extend(f"{offset:010d} 00000 n \n".encode())
    salida.extend(
        f"trailer << /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{inicio}\n%%EOF".encode()
    )
    return bytes(salida)


def _pdf_varias(paginas: list[list[tuple[int, str]]]) -> bytes:
    contenidos = []
    for lineas in paginas:
        y = 740
        comandos = ["BT"]
        for tamano, texto in lineas:
            if not texto:
                y -= 14
                continue
            comandos.append(f"/F1 {tamano} Tf")
            comandos.append(f"1 0 0 1 56 {y} Tm")
            comandos.append(f"({_escapar(texto)}) Tj")
            y -= tamano + 8
        comandos.append("ET")
        contenidos.append("\n".join(comandos).encode("latin-1", errors="replace"))
    fuente = 3 + len(contenidos) * 2
    hijos = " ".join(f"{3 + indice * 2} 0 R" for indice in range(len(contenidos)))
    objetos = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        f"<< /Type /Pages /Kids [{hijos}] /Count {len(contenidos)} >>".encode(),
    ]
    for indice, flujo in enumerate(contenidos):
        pagina = 3 + indice * 2
        objetos.append(
            f"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents {pagina + 1} 0 R /Resources << /Font << /F1 {fuente} 0 R >> >> >>".encode()
        )
        objetos.append(b"<< /Length %d >>\nstream\n" % len(flujo) + flujo + b"\nendstream")
    objetos.append(b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica /Encoding /WinAnsiEncoding >>")
    return _ensamblar(objetos)


def _ensamblar(objetos: list[bytes]) -> bytes:
    salida = bytearray(b"%PDF-1.4\n")
    offsets = []
    for indice, objeto in enumerate(objetos, start=1):
        offsets.append(len(salida))
        salida.extend(f"{indice} 0 obj\n".encode())
        salida.extend(objeto)
        salida.extend(b"\nendobj\n")
    inicio = len(salida)
    salida.extend(f"xref\n0 {len(objetos) + 1}\n".encode())
    salida.extend(b"0000000000 65535 f \n")
    for offset in offsets:
        salida.extend(f"{offset:010d} 00000 n \n".encode())
    salida.extend(
        f"trailer << /Size {len(objetos) + 1} /Root 1 0 R >>\nstartxref\n{inicio}\n%%EOF".encode()
    )
    return bytes(salida)


def _escapar(texto: str) -> str:
    return texto.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)")
