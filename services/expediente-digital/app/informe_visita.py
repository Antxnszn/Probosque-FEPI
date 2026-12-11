"""Validación del registro de campo, independiente de la dictaminación."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from fastapi import HTTPException

CAMPOS = {
    'CC': {'zona_forestal', 'densidad', 'edad', 'cobertura_bosque', 'cobertura_natural', 'cobertura_comercial', 'incendio', 'compensacion_carbono', 'tramos'},
    'PSA': {'zona_forestal', 'cobertura_forestal', 'cuenca_alta', 'cuenca_media', 'cuerpo_agua', 'tipo_cuerpo_agua', 'clase_agua', 'tala', 'plagas', 'incendio', 'cambio_suelo'},
    'RHF': {'cobertura_copa', 'cambio_suelo', 'tipo_vegetacion', 'zona_climatica', 'sobrevivencia', 'poligonos'},
    'PS': {'numero_poligonos', 'especies', 'sobrevivencia', 'area_natural', 'preparacion_terreno', 'pinus_patula', 'comercializacion', 'siniestro'},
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
            if not isinstance(valor, list) or len(valor) > 9:
                raise HTTPException(422, 'La medición por tipo de terreno es inválida')
            vistos = set()
            limpio = []
            for tramo in valor:
                if not isinstance(tramo, dict) or set(tramo) - {'concepto', 'zona', 'densidad', 'edad', 'cobertura'}:
                    raise HTTPException(422, 'La medición por tipo de terreno es inválida')
                concepto, zona = tramo.get('concepto'), tramo.get('zona')
                if concepto not in {'maderable', 'navideno', 'reforestacion'} or zona not in {'templada', 'semiarida', 'tropical'} or (concepto, zona) in vistos:
                    raise HTTPException(422, 'La medición por tipo de terreno es inválida')
                vistos.add((concepto, zona))
                item = {'concepto': concepto, 'zona': zona}
                if tramo.get('densidad') not in (None, ''):
                    item['densidad'] = _numero(tramo['densidad'], 100)
                if tramo.get('edad') not in (None, ''):
                    item['edad'] = _numero(tramo['edad'])
                if tramo.get('cobertura') not in (None, ''):
                    item['cobertura'] = _numero(tramo['cobertura'], 100)
                limpio.append(item)
            valor = limpio
        elif clave == 'poligonos':
            if not isinstance(valor, list) or len(valor) > 500:
                raise HTTPException(422, 'Lista de polígonos inválida')
            valor = [_numero(x) for x in valor]
        elif not isinstance(valor, str) or len(valor) > 4000:
            raise HTTPException(422, 'Texto inválido')
        resultado[clave] = valor
    if 'sobrevivencia' in resultado:
        claves = ('preservacion_2023', 'preservacion_2024', 'preservacion_2025') if fila.programa == 'RHF' else ('mantenimiento_2023', 'mantenimiento_2024', 'mantenimiento_2025')
        if not any(str((fila.datos_tecnicos or {}).get(k, '')).strip() not in ('', '0', '0.0') for k in claves):
            raise HTTPException(422, 'La sobrevivencia corresponde a preservación o mantenimiento')
    return resultado
