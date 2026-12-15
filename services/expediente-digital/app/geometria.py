import math
import re
from pathlib import Path

import shapefile

from app.config import settings

PRJ_WGS84 = (
    'GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],'
    'PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433],AUTHORITY["EPSG","4326"]]'
)


def carpeta_solicitud(solicitud_id: int) -> Path:
    destino = Path(settings.archivos_dir) / "solicitudes" / str(solicitud_id)
    destino.mkdir(parents=True, exist_ok=True)
    return destino


def nombre_seguro(nombre: str) -> str:
    limpio = re.sub(r"[^A-Za-z0-9._-]+", "_", nombre).strip("._")
    return (limpio or "archivo")[:80]


def anillo(vertices: list[dict]) -> list[tuple[float, float]]:
    puntos = [(float(vertice["lng"]), float(vertice["lat"])) for vertice in vertices]
    if len(puntos) < 3:
        raise ValueError("El polígono necesita al menos tres vértices")
    if puntos[0] != puntos[-1]:
        puntos.append(puntos[0])
    return puntos


def superficie_ha(puntos: list[tuple[float, float]]) -> float:
    latitud = sum(lat for _, lat in puntos) / len(puntos)
    metros_lon = 111_320 * math.cos(math.radians(latitud))
    metros_lat = 111_320
    planos = [(lon * metros_lon, lat * metros_lat) for lon, lat in puntos]
    area = 0.0
    for indice, (x, y) in enumerate(planos):
        siguiente_x, siguiente_y = planos[(indice + 1) % len(planos)]
        area += x * siguiente_y - siguiente_x * y
    return round(abs(area) / 2 / 10_000, 4)


def a_wkt(puntos: list[tuple[float, float]]) -> str:
    texto = ", ".join(f"{lon} {lat}" for lon, lat in puntos)
    return f"POLYGON(({texto}))"


def vertices_de(wkt: str | None) -> list[dict]:
    if not wkt or "POLYGON" not in wkt.upper() or "((" not in wkt:
        return []
    cuerpo = wkt[wkt.find("((") + 2: wkt.rfind("))")]
    puntos = []
    for parte in cuerpo.split(","):
        pedazos = parte.split()
        if len(pedazos) < 2:
            continue
        puntos.append({"lng": float(pedazos[0]), "lat": float(pedazos[1])})
    if len(puntos) > 1 and puntos[0] == puntos[-1]:
        puntos = puntos[:-1]
    return puntos


def escribir_shapefile(solicitud_id: int, puntos: list[tuple[float, float]]) -> str:
    destino = carpeta_solicitud(solicitud_id) / "predio"
    with shapefile.Writer(str(destino), shapeType=shapefile.POLYGON) as escritor:
        escritor.field("solicitud", "N", 10, 0)
        escritor.poly([puntos])
        escritor.record(solicitud_id)
    destino.with_suffix(".prj").write_text(PRJ_WGS84, encoding="utf-8")
    return str(destino.with_suffix(".shp"))


def leer_shapefile(shp: bytes, shx: bytes, dbf: bytes) -> list[tuple[float, float]]:
    import io

    with shapefile.Reader(shp=io.BytesIO(shp), shx=io.BytesIO(shx), dbf=io.BytesIO(dbf)) as lector:
        formas = lector.shapes()
        if not formas or not formas[0].points:
            raise ValueError("El shapefile no trae geometría")
        forma = formas[0]
        corte = forma.parts[1] if len(forma.parts) > 1 else len(forma.points)
        puntos = [(float(x), float(y)) for x, y in forma.points[:corte]]
    if len(puntos) < 4:
        raise ValueError("El shapefile no trae un polígono")
    return puntos


def _orientacion(a: tuple[float, float], b: tuple[float, float], c: tuple[float, float]) -> float:
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def _en_segmento(punto: tuple[float, float], a: tuple[float, float], b: tuple[float, float], tolerancia: float = 1e-9) -> bool:
    if abs(_orientacion(a, b, punto)) > tolerancia:
        return False
    return min(a[0], b[0]) - tolerancia <= punto[0] <= max(a[0], b[0]) + tolerancia and min(a[1], b[1]) - tolerancia <= punto[1] <= max(a[1], b[1]) + tolerancia


def punto_dentro(punto: tuple[float, float], anillo: list[tuple[float, float]]) -> bool:
    if len(anillo) < 3:
        return False
    for indice, origen in enumerate(anillo):
        if _en_segmento(punto, origen, anillo[(indice + 1) % len(anillo)]):
            return True
    dentro = False
    anterior = anillo[-1]
    for actual in anillo:
        if (actual[1] > punto[1]) != (anterior[1] > punto[1]):
            cruce = (anterior[0] - actual[0]) * (punto[1] - actual[1]) / (anterior[1] - actual[1]) + actual[0]
            if punto[0] < cruce:
                dentro = not dentro
        anterior = actual
    return dentro


def segmento_dentro(origen: tuple[float, float], destino: tuple[float, float], anillo: list[tuple[float, float]]) -> bool:
    if not punto_dentro(origen, anillo) or not punto_dentro(destino, anillo):
        return False
    for indice, a in enumerate(anillo):
        b = anillo[(indice + 1) % len(anillo)]
        o1, o2 = _orientacion(origen, destino, a), _orientacion(origen, destino, b)
        o3, o4 = _orientacion(a, b, origen), _orientacion(a, b, destino)
        if o1 == 0 or o2 == 0 or o3 == 0 or o4 == 0:
            continue
        if (o1 > 0) != (o2 > 0) and (o3 > 0) != (o4 > 0):
            return False
    for paso in range(1, 8):
        parte = paso / 8
        muestra = (origen[0] + (destino[0] - origen[0]) * parte, origen[1] + (destino[1] - origen[1]) * parte)
        if not punto_dentro(muestra, anillo):
            return False
    return True


def anillo_dentro(interno: list[tuple[float, float]], externo: list[tuple[float, float]]) -> bool:
    if len(interno) < 3 or len(externo) < 3:
        return False
    if any(not punto_dentro(punto, externo) for punto in interno):
        return False
    return all(segmento_dentro(interno[indice], interno[(indice + 1) % len(interno)], externo) for indice in range(len(interno)))
