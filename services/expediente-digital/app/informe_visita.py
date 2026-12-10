"""Validación del registro de campo, independiente de la dictaminación."""
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from zoneinfo import ZoneInfo

from fastapi import HTTPException

CAMPOS = {
    'CC': {'zona_forestal', 'densidad', 'edad', 'cobertura_bosque', 'compensacion_carbono'},
    'PSA': {'zona_forestal', 'cobertura_forestal', 'cuerpo_agua', 'tipo_cuerpo_agua', 'tala', 'cambio_suelo'},
    'RHF': {'cobertura_copa', 'sobrevivencia', 'poligonos'},
    'PS': {'numero_poligonos', 'especies', 'sobrevivencia', 'area_natural'},
    'MFS': {'masa_arbolada', 'sobreposicion', 'compatibilidad_area'},
}
TITULOS = {
    'zona_forestal': 'Zona forestal',
    'densidad': 'Densidad de arbolado (%)',
    'edad': 'Edad de establecimiento (años)',
    'cobertura_bosque': 'Cobertura de bosque natural',
    'compensacion_carbono': 'Otro mecanismo de compensación de carbono',
    'cobertura_forestal': 'Cobertura forestal (%)',
    'cuerpo_agua': 'Corriente o cuerpo de agua',
    'tipo_cuerpo_agua': 'Tipo de corriente o cuerpo de agua',
    'tala': 'Evidencia de tala',
    'cambio_suelo': 'Cambio de uso de suelo',
    'cobertura_copa': 'Cobertura de copa (%)',
    'sobrevivencia': 'Sobrevivencia (%)',
    'poligonos': 'Superficie de los polígonos (ha)',
    'numero_poligonos': 'Número de polígonos',
    'especies': 'Especies forestales',
    'area_natural': 'Área natural protegida',
    'masa_arbolada': 'Masa arbolada aprovechable',
    'sobreposicion': 'Sobreposición',
    'compatibilidad_area': 'Compatibilidad con el área natural',
}
PORCENTAJES = {'densidad', 'cobertura_forestal', 'cobertura_copa', 'sobrevivencia'}
OPCIONES = {'compensacion_carbono', 'cuerpo_agua', 'tala', 'cambio_suelo', 'area_natural', 'masa_arbolada', 'sobreposicion', 'compatibilidad_area'}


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
        elif clave in OPCIONES:
            if valor not in {'si', 'no', 'no_aplica', 'sin_determinar'}:
                raise HTTPException(422, 'Selecciona una opción válida')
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
