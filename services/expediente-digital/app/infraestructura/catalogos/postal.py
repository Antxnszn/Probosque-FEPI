"""Catálogo Nacional de Códigos Postales (SEPOMEX), de solo lectura.

El archivo oficial no se versiona. Se descarga con
`infra/catalogos/descargar_cp.sh` y se configura con `CATALOGO_POSTAL`.
"""

from dataclasses import dataclass
from pathlib import Path

from app.infraestructura.configuracion import settings

CAMPOS_MINIMOS = 6
_cache: dict = {"ruta": None, "mtime": None, "datos": None}


@dataclass(frozen=True)
class Asentamiento:
    nombre: str
    tipo: str
    municipio: str
    estado: str
    ciudad: str


def limpiar_cache() -> None:
    _cache.update({"ruta": None, "mtime": None, "datos": None})


def _ruta() -> Path | None:
    texto = (settings.catalogo_postal or "").strip()
    if not texto:
        return None
    ruta = Path(texto)
    return ruta if ruta.is_file() else None


def cargar() -> dict[str, list[Asentamiento]] | None:
    ruta = _ruta()
    if ruta is None:
        return None
    mtime = ruta.stat().st_mtime
    if _cache["ruta"] == str(ruta) and _cache["mtime"] == mtime:
        return _cache["datos"]
    datos: dict[str, list[Asentamiento]] = {}
    with ruta.open(encoding="latin-1") as archivo:
        for linea in archivo:
            campos = linea.rstrip("\r\n").split("|")
            if len(campos) < CAMPOS_MINIMOS or not campos[0].isdigit() or len(campos[0]) != 5:
                continue
            datos.setdefault(campos[0], []).append(
                Asentamiento(
                    nombre=campos[1].strip(),
                    tipo=campos[2].strip(),
                    municipio=campos[3].strip(),
                    estado=campos[4].strip(),
                    ciudad=campos[5].strip(),
                )
            )
    _cache.update({"ruta": str(ruta), "mtime": mtime, "datos": datos})
    return datos


def consultar(codigo: str) -> list[Asentamiento] | None:
    """Asentamientos del código postal; None si el catálogo no está disponible."""
    datos = cargar()
    if datos is None:
        return None
    return datos.get((codigo or "").strip(), [])
