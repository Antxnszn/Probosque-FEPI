"""Persistencia de los documentos que produce el Comité."""

from pathlib import Path

from app.infraestructura.configuracion import settings


def guardar_acuse_sesion(contenido: bytes, programa: str) -> str:
    destino = Path(settings.archivos_dir) / "comite"
    destino.mkdir(parents=True, exist_ok=True)
    nombre = f"acuse-sesion-{programa.strip().lower()}.pdf"
    (destino / nombre).write_bytes(contenido)
    return nombre
