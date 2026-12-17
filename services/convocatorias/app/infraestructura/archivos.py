"""Almacenamiento local de los archivos de una convocatoria."""

import json
import shutil
from pathlib import Path
from uuid import uuid4

from app.general.errores import ArchivoDemasiadoGrande, ArchivoInvalido, NoEncontrado
from app.infraestructura.configuracion import settings

PERMITIDOS = {".pdf", ".doc", ".docx", ".odt", ".xls", ".xlsx", ".png", ".jpg", ".jpeg", ".kml", ".kmz", ".zip"}
TOPE = 20 * 1024 * 1024
MENSAJE_FORMATO = "El archivo tiene que ser PDF, documento, hoja, imagen, KML o ZIP"


def carpeta(convocatoria_id: int) -> Path:
    destino = Path(settings.archivos_dir) / str(convocatoria_id)
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def _validar_sufijo(sufijo: str) -> None:
    if sufijo not in PERMITIDOS:
        raise ArchivoInvalido(MENSAJE_FORMATO)


def guardar_bytes(convocatoria_id: int, contenido: bytes, prefijo: str, sufijo: str) -> str:
    _validar_sufijo(sufijo)
    if not contenido or len(contenido) > TOPE:
        raise ArchivoInvalido("El archivo de la lista no es válido")
    relativo = f"{prefijo}-{uuid4().hex}{sufijo}"
    (carpeta(convocatoria_id) / relativo).write_bytes(contenido)
    return relativo


def guardar(convocatoria_id: int, nombre: str, contenido: bytes, prefijo: str) -> str:
    sufijo = Path(nombre or "").suffix.lower()
    _validar_sufijo(sufijo)
    if len(contenido) > TOPE:
        raise ArchivoDemasiadoGrande("El archivo pasa de 20 MB")
    if not contenido:
        raise ArchivoInvalido("El archivo está vacío")
    relativo = f"{prefijo}-{uuid4().hex}{sufijo}"
    (carpeta(convocatoria_id) / relativo).write_bytes(contenido)
    return relativo


def ruta_listas(convocatoria_id: int) -> Path:
    return Path(settings.archivos_dir) / str(convocatoria_id) / "listas.json"


def leer_listas(convocatoria_id: int) -> dict:
    ruta = ruta_listas(convocatoria_id)
    if not ruta.is_file():
        return {}
    try:
        datos = json.loads(ruta.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return datos if isinstance(datos, dict) else {}


def guardar_listas(convocatoria_id: int, datos: dict) -> None:
    ruta = ruta_listas(convocatoria_id)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(json.dumps(datos, ensure_ascii=False), encoding="utf-8")


def ruta_absoluta(convocatoria_id: int, relativo: str) -> Path:
    base = Path(settings.archivos_dir).resolve()
    destino = (base / str(convocatoria_id) / relativo).resolve()
    if base not in destino.parents or not destino.is_file():
        raise NoEncontrado("El archivo no está")
    return destino


def borrar_carpeta(convocatoria_id: int) -> None:
    destino = Path(settings.archivos_dir) / str(convocatoria_id)
    if destino.exists():
        shutil.rmtree(destino)
