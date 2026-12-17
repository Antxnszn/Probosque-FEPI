"""Lectura de archivos recibidos por la API, sin depender de FastAPI.

El adaptador HTTP entrega el objeto de carga; aquí solo se valida el contenido.
"""

from typing import BinaryIO, Protocol
from uuid import uuid4

from app.general.errores import ArchivoDemasiadoGrande, DatoInvalido
from app.infraestructura.geometria import carpeta_solicitud

TOPE = 20 * 1024 * 1024


class ArchivoSubido(Protocol):
    filename: str | None
    file: BinaryIO


def leer_pdf(archivo: ArchivoSubido | None) -> tuple[bytes, str] | None:
    if archivo is None or not (archivo.filename or "").strip():
        return None
    contenido = archivo.file.read(TOPE + 1)
    if len(contenido) > TOPE:
        raise ArchivoDemasiadoGrande("El archivo pasa de 20 MB")
    if not (archivo.filename or "").lower().endswith(".pdf") or not contenido.startswith(b"%PDF-"):
        raise DatoInvalido("La evidencia debe ser un PDF válido")
    return contenido, (archivo.filename or "contrato.pdf")[:240]


def guardar_pdf_subido(solicitud_id: int, archivo: ArchivoSubido) -> tuple[str, str]:
    """Guarda el PDF de una solicitud y devuelve su ruta relativa y su nombre original."""
    nombre = archivo.filename or "archivo.pdf"
    if not nombre.lower().endswith(".pdf"):
        raise DatoInvalido("El archivo tiene que ser PDF")
    contenido = archivo.file.read()
    if not contenido:
        raise DatoInvalido("El archivo está vacío")
    if len(contenido) > TOPE:
        raise ArchivoDemasiadoGrande("El archivo pasa de 20 MB")
    relativo = f"{uuid4().hex}.pdf"
    (carpeta_solicitud(solicitud_id) / relativo).write_bytes(contenido)
    return relativo, nombre


def leer_shape(archivo: ArchivoSubido, extension: str) -> bytes:
    """Lee una pieza de shapefile con el tope y la extensión esperada."""
    nombre = (archivo.filename or "").lower()
    if not nombre.endswith(extension):
        raise DatoInvalido(f"Falta el archivo {extension}")
    contenido = archivo.file.read()
    if not contenido:
        raise DatoInvalido("El archivo está vacío")
    if len(contenido) > TOPE:
        raise ArchivoDemasiadoGrande("El archivo pasa de 20 MB")
    return contenido
