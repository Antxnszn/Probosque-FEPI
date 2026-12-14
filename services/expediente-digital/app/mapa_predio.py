"""Mapa del predio con el mismo fondo que el llenado de la solicitud."""

import io
import json
import math
import urllib.request
from pathlib import Path

ANCHO = 960
ALTO = 640
MARGEN = 40
AGENTE = "PROBOSQUE-FEPI/1.0 (expediente del predio)"
_CONTORNOS: dict | None = None


def _mundo(lon: float, lat: float, zoom: int) -> tuple[float, float]:
    lat = max(min(lat, 85.05112878), -85.05112878)
    seno = math.sin(math.radians(lat))
    escala = 256 * (2**zoom)
    x = (lon + 180) / 360 * escala
    y = (1 - math.log((1 + seno) / (1 - seno)) / (2 * math.pi)) / 2 * escala
    return x, y


def _contornos() -> dict:
    global _CONTORNOS
    if _CONTORNOS is None:
        ruta = Path(__file__).with_name("contornos_municipio.json")
        _CONTORNOS = json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}
    return _CONTORNOS


def _tesela(zoom: int, columna: int, fila: int):
    from PIL import Image

    limite = 2**zoom
    if columna < 0 or fila < 0 or columna >= limite or fila >= limite:
        return Image.new("RGB", (256, 256), (232, 232, 228))
    url = f"https://tile.openstreetmap.org/{zoom}/{columna}/{fila}.png"
    pedido = urllib.request.Request(url, headers={"User-Agent": AGENTE})
    with urllib.request.urlopen(pedido, timeout=8) as respuesta:
        return Image.open(io.BytesIO(respuesta.read())).convert("RGB")


def jpeg_mapa(puntos: list[tuple[float, float]], municipio: str) -> bytes | None:
    if len(puntos) < 3:
        return None
    try:
        from PIL import Image, ImageDraw
    except ImportError:
        return None
    longitudes = [punto[0] for punto in puntos]
    latitudes = [punto[1] for punto in puntos]
    span_x = max(max(longitudes) - min(longitudes), 0.012)
    span_y = max(max(latitudes) - min(latitudes), 0.012)
    min_lon = min(longitudes) - span_x * 0.7
    max_lon = max(longitudes) + span_x * 0.7
    min_lat = min(latitudes) - span_y * 0.7
    max_lat = max(latitudes) + span_y * 0.7
    zoom = 8
    for candidato in range(15, 7, -1):
        x0, y0 = _mundo(min_lon, max_lat, candidato)
        x1, y1 = _mundo(max_lon, min_lat, candidato)
        if x1 - x0 <= ANCHO - 2 * MARGEN and y1 - y0 <= ALTO - 2 * MARGEN:
            zoom = candidato
            break
    x0, y0 = _mundo(min_lon, max_lat, zoom)
    x1, y1 = _mundo(max_lon, min_lat, zoom)
    origen_x = (x0 + x1) / 2 - ANCHO / 2
    origen_y = (y0 + y1) / 2 - ALTO / 2
    lienzo = Image.new("RGB", (ANCHO, ALTO), (232, 232, 228))
    columna_0 = math.floor(origen_x / 256)
    fila_0 = math.floor(origen_y / 256)
    columna_1 = math.floor((origen_x + ANCHO) / 256)
    fila_1 = math.floor((origen_y + ALTO) / 256)
    if (columna_1 - columna_0 + 1) * (fila_1 - fila_0 + 1) > 25:
        return None
    try:
        for columna in range(columna_0, columna_1 + 1):
            for fila in range(fila_0, fila_1 + 1):
                tesela = _tesela(zoom, columna, fila)
                lienzo.paste(tesela, (round(columna * 256 - origen_x), round(fila * 256 - origen_y)))
    except Exception:
        return None

    def pixel(lon: float, lat: float) -> tuple[float, float]:
        x, y = _mundo(lon, lat, zoom)
        return x - origen_x, y - origen_y

    capa = Image.new("RGBA", lienzo.size, (0, 0, 0, 0))
    trazo = ImageDraw.Draw(capa)
    for anillo in _contornos().get(municipio) or []:
        marca = [pixel(lng, lat) for lat, lng in anillo]
        if len(marca) < 3:
            continue
        trazo.polygon(marca, fill=(142, 163, 179, 40))
        trazo.line(marca + [marca[0]], fill=(110, 132, 150, 230), width=2)
    predio = [pixel(lon, lat) for lon, lat in puntos]
    trazo.polygon(predio, fill=(47, 107, 69, 100))
    trazo.line(predio + [predio[0]], fill=(47, 107, 69, 255), width=4)
    salida = io.BytesIO()
    Image.alpha_composite(lienzo.convert("RGBA"), capa).convert("RGB").save(salida, format="JPEG", quality=82)
    return salida.getvalue()
