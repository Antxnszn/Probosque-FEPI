"""Adaptación de los datos del informe y de la minuta de seguimiento."""

import json
from datetime import datetime
from zoneinfo import ZoneInfo

from app.general.errores import DatoInvalido
from app.general.visita import validar_medicion
from app.programas.visita import visita_de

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


def validar(fila, cuerpo):
    return validar_medicion(
        visita_de(fila.programa), fila, cuerpo.datos, finalizado=cuerpo.estado == "finalizado",
        fecha=cuerpo.fecha_visita, hoy=datetime.now(ZoneInfo("America/Mexico_City")).date(),
    )


def medicion_visita(fila, texto):
    bruto = str(texto or '').strip()
    if not bruto:
        return None
    try:
        datos = json.loads(bruto)
    except json.JSONDecodeError:
        raise DatoInvalido('La medición de la visita no es válida')
    if not isinstance(datos, dict):
        raise DatoInvalido('La medición de la visita no es válida')

    # La minuta periódica registra una medición sin finalizar el informe técnico.
    return validar_medicion(visita_de(fila.programa), fila, datos, finalizado=False) or None
