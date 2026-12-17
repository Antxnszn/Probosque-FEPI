"""Geometría de predios y restauración, en el mismo sistema de coordenadas que la captura."""

import math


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
