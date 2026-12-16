"""FO-PB-501 y FO-PB-502 llenos al enviar, con la firma de quien solicita."""

from uuid import uuid4

from sqlalchemy.orm import Session

from app.programas.postulacion import postulacion_de
from app.infraestructura.persistencia.firma import firma_de
from app.infraestructura.geometria import carpeta_solicitud
from app.infraestructura.modelos import DocumentoSolicitud, Solicitud
from app.infraestructura.documentos.plantilla_oficial import docx_501, docx_502, pdf_de_docx

CLASE_501 = "fo_pb_501_llenado"
CLASE_502 = "fo_pb_502_llenado"
CLASES = {CLASE_501, CLASE_502}


def escribir_formatos(db: Session, fila: Solicitud) -> None:
    codigo = firma_de(db, fila.cuenta_id)
    fila.firma_codigo = codigo
    carpeta_trabajo = carpeta_solicitud(fila.id)
    piezas = (
        (CLASE_501, _titulo_501(fila.programa), pdf_de_docx(docx_501(fila, codigo), carpeta_trabajo / "fo-pb-501.docx")),
        (CLASE_502, "FO-PB-502. Registro de la persona solicitante", pdf_de_docx(docx_502(fila, codigo), carpeta_trabajo / "fo-pb-502.docx")),
    )
    carpeta = carpeta_solicitud(fila.id)
    for clase, titulo, contenido in piezas:
        documento = next((item for item in fila.documentos if item.clase == clase), None)
        if documento is None:
            documento = DocumentoSolicitud(
                solicitud_id=fila.id,
                clase=clase,
                titulo=titulo,
                nombre=f"{titulo}.pdf",
                ruta=f"{uuid4().hex}.pdf",
            )
            db.add(documento)
        else:
            documento.titulo = titulo
        temporal = carpeta / f"{uuid4().hex}.tmp"
        try:
            temporal.write_bytes(contenido)
            temporal.replace(carpeta / documento.ruta)
        finally:
            temporal.unlink(missing_ok=True)


def actualizar_501(db: Session, fila: Solicitud) -> None:
    codigo = fila.firma_codigo or firma_de(db, fila.cuenta_id)
    fila.firma_codigo = codigo
    contenido = pdf_de_docx(docx_501(fila, codigo), carpeta_solicitud(fila.id) / "fo-pb-501.docx")
    documento = next((item for item in fila.documentos if item.clase == CLASE_501), None)
    if documento is None:
        documento = DocumentoSolicitud(
            solicitud_id=fila.id,
            clase=CLASE_501,
            titulo=_titulo_501(fila.programa),
            nombre=f"{_titulo_501(fila.programa)}.pdf",
            ruta=f"{uuid4().hex}.pdf",
        )
        db.add(documento)
    else:
        documento.titulo = _titulo_501(fila.programa)
    carpeta = carpeta_solicitud(fila.id)
    temporal = carpeta / f"{uuid4().hex}.tmp"
    try:
        temporal.write_bytes(contenido)
        temporal.replace(carpeta / documento.ruta)
    finally:
        temporal.unlink(missing_ok=True)


def _titulo_501(programa: str) -> str:
    return postulacion_de(programa).titulo_501
