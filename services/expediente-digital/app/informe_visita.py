"""Validación del registro de campo, independiente de la dictaminación."""
import json
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from fastapi import HTTPException

from app.metricas_visita import PERFILES

ARBOLES = (
    "Pino ocote",
    "Pino triste",
    "Pino blanco",
    "Pino de altura",
    "Oyamel",
    "Encino",
    "Cedro blanco",
    "Mezquite",
    "Huizache",
    "Copal",
    "Tepehuaje",
)

CAMPOS = {
    'CC': {'zona_forestal', 'densidad', 'edad', 'cobertura_bosque', 'cobertura_natural', 'cobertura_comercial', 'incendio', 'compensacion_carbono', 'tramos', 'sitios', 'inventario'},
    'PSA': {'zona_forestal', 'cobertura_forestal', 'cuenca_alta', 'cuenca_media', 'cuerpo_agua', 'tipo_cuerpo_agua', 'clase_agua', 'tala', 'plagas', 'incendio', 'cambio_suelo', 'tramos', 'lluvia', 'infiltracion', 'pendiente'},
    'RHF': {'cobertura_copa', 'cambio_suelo', 'tipo_vegetacion', 'zona_climatica', 'sobrevivencia', 'poligonos', 'tramos', 'plantas_vistas', 'obras_suelo'},
    'PS': {'numero_poligonos', 'especies', 'sobrevivencia', 'area_natural', 'preparacion_terreno', 'pinus_patula', 'comercializacion', 'siniestro', 'tramos', 'inventario'},
    'MFS': {'masa_arbolada', 'sobreposicion', 'compatibilidad_area'},
}
TITULOS = {
    'zona_forestal': 'Zona forestal',
    'densidad': 'Densidad de arbolado (%)',
    'edad': 'Edad de establecimiento (años)',
    'cobertura_bosque': 'Cobertura de bosque natural',
    'cobertura_natural': 'Cobertura de bosque natural en la reforestación (%)',
    'cobertura_comercial': 'Cobertura de bosque natural en la plantación comercial (%)',
    'incendio': 'Incendio esta temporada o la anterior',
    'compensacion_carbono': 'Otro mecanismo de compensación de carbono',
    'cobertura_forestal': 'Cobertura arbolada (%)',
    'cuenca_alta': 'Superficie en cuenca alta (%)',
    'cuenca_media': 'Superficie en cuenca media o baja (%)',
    'cuerpo_agua': 'Corriente o cuerpo de agua',
    'tipo_cuerpo_agua': 'Tipo de corriente o cuerpo de agua',
    'clase_agua': 'Clase de corriente o cuerpo de agua',
    'tala': 'Tala clandestina',
    'plagas': 'Plagas o enfermedades',
    'cambio_suelo': 'Cambio de uso de suelo',
    'cobertura_copa': 'Cobertura arbórea (%)',
    'tipo_vegetacion': 'Tipo de vegetación',
    'zona_climatica': 'Zona climática',
    'sobrevivencia': 'Sobrevivencia (%)',
    'poligonos': 'Superficie de los polígonos (ha)',
    'numero_poligonos': 'Número de polígonos',
    'especies': 'Especies forestales',
    'preparacion_terreno': 'Preparación del terreno antes de plantar',
    'pinus_patula': 'Especie Pinus patula',
    'comercializacion': 'Plantación navideña en comercialización',
    'siniestro': 'Siniestro con baja de densidad',
    'area_natural': 'Área natural protegida federal',
    'masa_arbolada': 'Masa arbolada aprovechable',
    'sobreposicion': 'Sobreposición',
    'compatibilidad_area': 'Compatibilidad con el área natural',
    'sitios': 'Sitios medidos',
    'inventario': 'Especies medidas',
    'lluvia': 'Lluvia del periodo (mm)',
    'infiltracion': 'Infiltración del suelo (mm/h)',
    'pendiente': 'Pendiente (%)',
    'plantas_vistas': 'Plantas vistas',
    'obras_suelo': 'Obras de suelo vistas',
}
PORCENTAJES = {'densidad', 'cobertura_forestal', 'cobertura_natural', 'cobertura_comercial', 'cobertura_copa', 'sobrevivencia', 'cuenca_alta', 'cuenca_media'}
OPCIONES = {'compensacion_carbono', 'cuerpo_agua', 'tala', 'plagas', 'incendio', 'cambio_suelo', 'area_natural', 'preparacion_terreno', 'pinus_patula', 'comercializacion', 'siniestro', 'masa_arbolada', 'sobreposicion', 'compatibilidad_area'}
CERRADAS = {'clase_agua': {'permanente', 'intermitente', 'ninguno'}, 'zona_climatica': {'templada', 'calida'}}


def _numero(valor, maximo=None, entero=False):
    if isinstance(valor, bool):
        raise HTTPException(422, 'Valor numérico inválido')
    try:
        numero = Decimal(str(valor))
        if not numero.is_finite() or numero < 0 or (maximo is not None and numero > maximo) or (entero and numero != numero.to_integral_value()):
            raise ValueError
    except (InvalidOperation, ValueError, TypeError):
        raise HTTPException(422, 'Valor numérico fuera de rango')
    return str(numero)


def _hectareas(fila, clave):
    return str((fila.datos_tecnicos or {}).get(clave, '')).strip() not in ('', '0', '0.0')


def _tramos(programa, valor, fila):
    esquemas = {
        'CC': {'conceptos': {'maderable', 'navideno', 'reforestacion'}, 'zonas': {'templada', 'semiarida', 'tropical'}, 'zona': True, 'medidas': {'densidad': 100, 'edad': None, 'cobertura': 100}, 'claves': {'concepto', 'zona', 'densidad', 'edad', 'cobertura'}},
        'PSA': {'conceptos': {'templado', 'tropical', 'semiarida'}, 'zonas': set(), 'zona': False, 'medidas': {'cobertura': 100}, 'claves': {'concepto', 'cobertura'}},
        'RHF': {'conceptos': {'preservacion_2023', 'preservacion_2024', 'preservacion_2025'}, 'zonas': {'templada', 'calida'}, 'zona': False, 'medidas': {'sobrevivencia': 100}, 'claves': {'concepto', 'zona', 'sobrevivencia'}},
        'PS': {'conceptos': {'mantenimiento_2023', 'mantenimiento_2024', 'mantenimiento_2025'}, 'zonas': set(), 'zona': False, 'medidas': {'sobrevivencia': 100}, 'claves': {'concepto', 'sobrevivencia'}},
    }
    esquema = esquemas.get(programa)
    if esquema is None or not isinstance(valor, list) or len(valor) > 9:
        raise HTTPException(422, 'La medición por tipo de terreno es inválida')
    vistos = set()
    limpio = []
    for tramo in valor:
        if not isinstance(tramo, dict) or set(tramo) - esquema['claves']:
            raise HTTPException(422, 'La medición por tipo de terreno es inválida')
        concepto, zona = tramo.get('concepto'), tramo.get('zona')
        if concepto not in esquema['conceptos'] or (concepto, zona) in vistos or (esquema['zona'] and zona not in esquema['zonas']) or (zona not in (None, '') and zona not in esquema['zonas']):
            raise HTTPException(422, 'La medición por tipo de terreno es inválida')
        if programa in {'RHF', 'PS'} and not _hectareas(fila, concepto):
            raise HTTPException(422, 'La sobrevivencia corresponde a preservación o mantenimiento')
        vistos.add((concepto, zona))
        item = {'concepto': concepto}
        if zona not in (None, ''):
            item['zona'] = zona
        for medida, maximo in esquema['medidas'].items():
            if tramo.get(medida) not in (None, ''):
                item[medida] = _numero(tramo[medida], maximo)
        limpio.append(item)
    return limpio


def validar(fila, cuerpo):
    datos = cuerpo.datos
    if fila.programa not in CAMPOS or set(datos) - CAMPOS[fila.programa]:
        raise HTTPException(422, 'Hay campos que no corresponden al programa')
    if fila.programa == 'MFS' and cuerpo.fecha_visita:
        raise HTTPException(422, 'Manejo Forestal Sustentable utiliza revisión de gabinete')
    if cuerpo.fecha_visita and cuerpo.fecha_visita > datetime.now(ZoneInfo('America/Mexico_City')).date():
        raise HTTPException(422, 'La fecha efectiva no puede ser futura')
    resultado = {}
    for clave, valor in datos.items():
        if valor is None or valor == '':
            continue
        if clave in PORCENTAJES:
            valor = _numero(valor, 100)
        elif clave in {'edad', 'numero_poligonos'}:
            valor = _numero(valor, entero=clave == 'numero_poligonos')
        elif clave in CERRADAS:
            if valor not in CERRADAS[clave]:
                raise HTTPException(422, 'Selecciona una opción válida')
        elif clave in OPCIONES:
            if valor not in {'si', 'no', 'no_aplica', 'sin_determinar'}:
                raise HTTPException(422, 'Selecciona una opción válida')
        elif clave == 'tramos':
            valor = _tramos(fila.programa, valor, fila)
        elif clave == 'poligonos':
            if not isinstance(valor, list) or len(valor) > 500:
                raise HTTPException(422, 'Lista de polígonos inválida')
            valor = [_numero(x) for x in valor]
        elif clave == 'inventario':
            valor = _inventario(fila.programa, valor)
        elif clave == 'sitios':
            valor = _numero(valor, 500, entero=True)
        elif clave == 'lluvia':
            valor = _numero(valor, 5000)
        elif clave == 'infiltracion':
            valor = _numero(valor, 1000)
        elif clave == 'pendiente':
            valor = _numero(valor, 100)
        elif clave in {'plantas_vistas', 'obras_suelo'}:
            valor = _numero(valor, 100000000, entero=True)
        elif not isinstance(valor, str) or len(valor) > 4000:
            raise HTTPException(422, 'Texto inválido')
        resultado[clave] = valor
    if 'sobrevivencia' in resultado:
        claves = ('preservacion_2023', 'preservacion_2024', 'preservacion_2025') if fila.programa == 'RHF' else ('mantenimiento_2023', 'mantenimiento_2024', 'mantenimiento_2025')
        if not any(str((fila.datos_tecnicos or {}).get(k, '')).strip() not in ('', '0', '0.0') for k in claves):
            raise HTTPException(422, 'La sobrevivencia corresponde a preservación o mantenimiento')
    return resultado


def _arbol(especie: str) -> str:
    clave = especie.casefold()
    for nombre in ARBOLES:
        if nombre.casefold() == clave:
            return nombre
    for perfil in PERFILES.values():
        if perfil["nombre"].casefold() == clave:
            return perfil["nombre"]
    raise HTTPException(422, "La especie se elige de la lista de árboles")


def _pieza_inventario(programa, fila):
    if not isinstance(fila, dict):
        raise HTTPException(422, 'La medición por especie es inválida')
    especie = ' '.join(str(fila.get('especie') or '').split())
    if not especie:
        return None
    if len(especie) > 120:
        raise HTTPException(422, 'El nombre de la especie es demasiado largo')
    if programa == 'CC':
        especie = _arbol(especie)
        return {
            'especie': especie,
            'arboles_ha': _numero(fila.get('arboles_ha') or 0),
            'diametro': _numero(fila.get('diametro') or 0, 500),
            'altura': _numero(fila.get('altura') or 0, 200),
        }
    if programa == 'PS':
        return {'especie': especie, 'plantas': _numero(fila.get('plantas') or 0, 100000000, entero=True)}
    raise HTTPException(422, 'La medición por especie no corresponde a este programa')


def _inventario(programa, valor):
    if not isinstance(valor, list) or len(valor) > 30:
        raise HTTPException(422, 'La medición por especie es inválida')
    limpio = []
    for fila in valor:
        pieza = _pieza_inventario(programa, fila)
        if pieza is not None:
            limpio.append(pieza)
    return limpio


def medicion_visita(fila, texto):
    bruto = str(texto or '').strip()
    if not bruto:
        return None
    try:
        datos = json.loads(bruto)
    except json.JSONDecodeError:
        raise HTTPException(422, 'La medición de la visita no es válida')
    if not isinstance(datos, dict):
        raise HTTPException(422, 'La medición de la visita no es válida')

    class Cuerpo:
        fecha_visita = None

    cuerpo = Cuerpo()
    cuerpo.datos = datos
    limpio = validar(fila, cuerpo)
    return limpio or None
