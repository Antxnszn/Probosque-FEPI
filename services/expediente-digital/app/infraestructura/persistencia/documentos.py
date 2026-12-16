"""Alta de documentos del expediente en disco y en su tabla."""

from uuid import uuid4

from sqlalchemy.orm import Session

from app.infraestructura.geometria import carpeta_solicitud
from app.infraestructura.modelos import DocumentoSolicitud


def guardar_archivo(
    solicitud_id: int,
    contenido: bytes,
    nombre: str,
    clase: str,
    titulo: str,
    quien_id: int,
    db: Session,
) -> DocumentoSolicitud:
    ruta = f"{uuid4().hex}.pdf"
    (carpeta_solicitud(solicitud_id) / ruta).write_bytes(contenido)
    documento = DocumentoSolicitud(
        solicitud_id=solicitud_id,
        clase=clase,
        nombre=nombre,
        titulo=titulo,
        subido_por=quien_id,
        ruta=ruta,
    )
    db.add(documento)
    db.flush()
    return documento
