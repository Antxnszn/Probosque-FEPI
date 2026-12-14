"""Polígono sintético contenido en los contornos simplificados del frontend."""
import json
import math
import struct
from pathlib import Path

CONTORNOS = Path(__file__).resolve().parents[3] / 'frontend/src/features/tramite/contornosMunicipio.ts'
PRJ = 'GEOGCS["WGS 84",DATUM["WGS_1984",SPHEROID["WGS 84",6378137,298.257223563]],PRIMEM["Greenwich",0],UNIT["degree",0.0174532925199433],AUTHORITY["EPSG","4326"]]'


def dentro(x, y, ring):
    resultado = False
    for a, b in zip(ring, ring[1:] + ring[:1]):
        y1, x1 = a
        y2, x2 = b
        if (y1 > y) != (y2 > y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1:
            resultado = not resultado
    return resultado


def distancia(x, y, ring):
    menor = float('inf')
    for a, b in zip(ring, ring[1:] + ring[:1]):
        y1, x1 = a
        y2, x2 = b
        dx, dy = x2-x1, y2-y1
        t = max(0, min(1, ((x-x1)*dx+(y-y1)*dy)/(dx*dx+dy*dy))) if dx or dy else 0
        menor = min(menor, math.hypot(x-x1-t*dx, y-y1-t*dy))
    return menor


def generar(municipio, hectareas, destino):
    raw = CONTORNOS.read_text(encoding='utf-8').split(' = ', 1)[1].strip().removesuffix(';')
    anillos = json.loads(raw).get(municipio)
    if not anillos:
        raise ValueError('No hay contorno municipal local; no se puede verificar la geometría.')
    ring = max(anillos, key=len)
    ys, xs = zip(*ring)
    mejor = None
    for i in range(1, 80):
        for j in range(1, 80):
            x = min(xs)+(max(xs)-min(xs))*i/80
            y = min(ys)+(max(ys)-min(ys))*j/80
            if dentro(x, y, ring):
                d = distancia(x, y, ring)
                if mejor is None or d > mejor[0]:
                    mejor = d, x, y
    if not mejor:
        raise ValueError('No se encontró un punto interior en el contorno simplificado.')
    _, x, y = mejor
    metros = math.sqrt(hectareas * 10000)
    dx = metros / (2 * 111320 * math.cos(math.radians(y)))
    dy = metros / (2 * 111320)
    # El círculo circunscrito debe quedar dentro y no tocar ningún segmento del contorno.
    if distancia(x, y, ring) <= math.hypot(dx, dy):
        raise ValueError('El polígono no cabe con seguridad dentro del contorno simplificado.')
    puntos = [(x-dx,y-dy),(x-dx,y+dy),(x+dx,y+dy),(x+dx,y-dy),(x-dx,y-dy)]
    bbox = (x-dx,y-dy,x+dx,y+dy)
    shape = struct.pack('<i4d2i', 5, *bbox, 1, 5) + struct.pack('<i', 0) + b''.join(struct.pack('<2d', *p) for p in puntos)
    def header(length):
        return struct.pack('>7i', 9994,0,0,0,0,0,length) + struct.pack('<2i8d',1000,5,*bbox,0,0,0,0)
    destino.mkdir(parents=True, exist_ok=True)
    base = destino / 'poligono_ficticio'
    base.with_suffix('.shp').write_bytes(header((108+len(shape))//2)+struct.pack('>2i',1,len(shape)//2)+shape)
    base.with_suffix('.shx').write_bytes(header(54)+struct.pack('>2i',50,len(shape)//2))
    # DBF III, un campo de texto y un registro, sin datos personales.
    dbf = bytearray(32); dbf[0]=3; dbf[1:4]=bytes([126,1,1]); struct.pack_into('<IHH',dbf,4,1,65,11)
    field = bytearray(32); field[:7]=b'PRUEBA\0'; field[11]=ord('C'); field[16]=10
    base.with_suffix('.dbf').write_bytes(dbf+field+b'\r'+b' '+b'FICTICIO  '+b'\x1a')
    base.with_suffix('.prj').write_text(PRJ, encoding='ascii')
    return [base.with_suffix(ext) for ext in ('.shp','.shx','.dbf','.prj')]
