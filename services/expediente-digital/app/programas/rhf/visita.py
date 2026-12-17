import math
from decimal import Decimal
from functools import partial

from app.general.visita import Tramos, Visita, conteo, numero, opcion, porcentaje, texto
from app.general.errores import DatoInvalido
from app.general.requisitos import positivo
from app.general.geometria import anillo_dentro, punto_dentro, segmento_dentro, superficie_ha, vertices_de
from app.programas.rhf.postulacion import ERROR_POLIGONO, MINIMO_POLIGONO, MINIMO_PREDIO, TECNICOS


def poligonos(valor):
    if not isinstance(valor, list) or len(valor) > 40:
        raise DatoInvalido("Lista de polígonos inválida")
    return [numero(x) for x in valor]


def _punto(valor) -> tuple[float, float]:
    if not isinstance(valor, dict):
        raise DatoInvalido('El polígono de restauración trae un punto inválido')
    try:
        lng, lat = float(valor.get('lng')), float(valor.get('lat'))
    except (TypeError, ValueError):
        raise DatoInvalido('El polígono de restauración trae un punto inválido')
    if not (math.isfinite(lng) and math.isfinite(lat) and -180 <= lng <= 180 and -90 <= lat <= 90):
        raise DatoInvalido('El polígono de restauración trae un punto inválido')
    return lng, lat


def _dibujo(valor, abierto: bool):
    if not isinstance(valor, list):
        raise DatoInvalido('El dibujo de la restauración es inválido')
    if abierto:
        if len(valor) > 400 or any(isinstance(vertice, list) for vertice in valor):
            raise DatoInvalido('El dibujo de la restauración es inválido')
        return [{'lng': punto[0], 'lat': punto[1]} for punto in (_punto(vertice) for vertice in valor)]
    if len(valor) > 40:
        raise DatoInvalido('El dibujo de la restauración es inválido')
    anillos = []
    for anillo in valor:
        if not isinstance(anillo, list) or len(anillo) < 3 or len(anillo) > 400:
            raise DatoInvalido('El polígono de restauración necesita al menos tres puntos')
        anillos.append([{'lng': punto[0], 'lat': punto[1]} for punto in (_punto(vertice) for vertice in anillo)])
    return anillos


def _limite_original(fila) -> list[tuple[float, float]]:
    registro = fila.validacion_superficie or {}
    propuesto = registro.get('poligono_solicitante') if isinstance(registro, dict) else None
    vertices = propuesto.get('vertices') if isinstance(propuesto, dict) else None
    if not vertices:
        vertices = vertices_de(fila.wkt)
    puntos = []
    for vertice in vertices or []:
        if isinstance(vertice, dict) and vertice.get('lng') is not None and vertice.get('lat') is not None:
            puntos.append((float(vertice['lng']), float(vertice['lat'])))
    if len(puntos) > 1 and puntos[0] == puntos[-1]:
        puntos = puntos[:-1]
    return puntos


def _cabe(anillo: list[dict], limite: list[tuple[float, float]]) -> bool:
    puntos = [(float(vertice['lng']), float(vertice['lat'])) for vertice in anillo]
    if len(puntos) >= 3:
        return anillo_dentro(puntos, limite)
    return all(punto_dentro(punto, limite) for punto in puntos) and all(segmento_dentro(puntos[indice], puntos[indice + 1], limite) for indice in range(len(puntos) - 1))


def comprobar(fila, resultado, finalizado):
    if (resultado.get('dibujo_poligonos') or resultado.get('dibujo_activo')):
        limite = _limite_original(fila)
        if len(limite) < 3:
            raise DatoInvalido('La solicitud no tiene el polígono original')
        anillos = list(resultado.get('dibujo_poligonos') or [])
        activo = resultado.get('dibujo_activo') or []
        if activo:
            anillos = [*anillos, activo]
        if any(not _cabe(anillo, limite) for anillo in anillos):
            raise DatoInvalido('El polígono de restauración queda fuera del polígono de la solicitud')
        if resultado.get('dibujo_poligonos'):
            resultado['poligonos'] = [str(superficie_ha([(float(punto['lng']), float(punto['lat'])) for punto in anillo] + [(float(anillo[0]['lng']), float(anillo[0]['lat']))])) for anillo in resultado['dibujo_poligonos']]
    if finalizado and any(Decimal(str(item)) < MINIMO_POLIGONO for item in resultado.get('poligonos') or []):
        raise DatoInvalido(ERROR_POLIGONO)
    _validar_zonas(fila, resultado)


def _validar_zonas(fila, resultado) -> None:
    """La planta sale de la zona. El predio cubre modalidad dos y Bosques de Agua; cada año, su preservación."""
    datos = fila.datos_tecnicos or {}
    if (positivo(datos, "modalidad_dos") or positivo(datos, "bosques_agua")) and resultado.get("zona_climatica") not in ("templada", "calida"):
        raise DatoInvalido("Indica la zona climática del predio")
    zonas = {
        tramo.get("concepto"): tramo.get("zona")
        for tramo in resultado.get("tramos") or []
        if isinstance(tramo, dict)
    }
    for anio in ("2023", "2024", "2025"):
        if positivo(datos, f"preservacion_{anio}") and zonas.get(f"preservacion_{anio}") not in ("templada", "calida"):
            raise DatoInvalido(f"Indica la zona climática de la preservación {anio}")


PRESERVACION = tuple(k for k, _ in TECNICOS if k.startswith("preservacion_"))

VISITA = Visita(
    declaracion=tuple(k for k, _ in TECNICOS),
    parametros=("cambio_suelo", "cobertura_copa", "sobrevivencia", "tipo_vegetacion", "zona_climatica",
                *(f"rhf_{k.removeprefix('preservacion_')}_{campo}" for k in PRESERVACION for campo in ("zona", "sobrevivencia"))),
    limites_predio=(MINIMO_PREDIO, MINIMO_POLIGONO),
    campos={
        "cambio_suelo": opcion,
        "cobertura_copa": porcentaje,
        "dibujo_activo": partial(_dibujo, abierto=True),
        "dibujo_poligonos": partial(_dibujo, abierto=False),
        "obras_suelo": conteo,
        "plantas_vistas": conteo,
        "poligonos": poligonos,
        "sobrevivencia": porcentaje,
        "tipo_vegetacion": texto,
        "zona_climatica": partial(opcion, opciones=('calida', 'templada')),
    },
    campos_lista=("cobertura_copa", "sobrevivencia"),
    tramos=Tramos(
        campo_lista=lambda concepto: ("sobrevivencia", f"rhf_{concepto.removeprefix('preservacion_')}_sobrevivencia"),
        conceptos=PRESERVACION,
        medidas=(('sobrevivencia', 100),),
        zonas=('calida', 'templada'),
        exige_superficie=True,
    ),
    comprobar=comprobar,
)
