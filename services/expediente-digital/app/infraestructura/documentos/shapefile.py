"""Empaquetado del shapefile del predio para su descarga."""

import io
import zipfile

from app.infraestructura.geometria import carpeta_solicitud


def paquete(solicitud_id: int) -> bytes | None:
    carpeta = carpeta_solicitud(solicitud_id)
    piezas = [carpeta / f"predio{extension}" for extension in (".shp", ".shx", ".dbf", ".prj")]
    if not all(pieza.exists() for pieza in piezas[:3]):
        return None
    contenido = io.BytesIO()
    with zipfile.ZipFile(contenido, "w") as archivo:
        for pieza in piezas:
            if pieza.exists():
                archivo.write(pieza, pieza.name)
    return contenido.getvalue()
