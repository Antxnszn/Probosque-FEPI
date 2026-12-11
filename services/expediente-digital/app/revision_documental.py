"""Operaciones sobre las revisiones documentales existentes en JSON."""

from datetime import datetime, timezone

from fastapi import HTTPException


def publico(revisiones, correccion_legada=''):
    """Sólo comunicaciones explícitas; las notas jurídicas antiguas no son públicas."""
    resultado = []
    for item in revisiones or []:
        legado_comunicado = bool(item.get('nota') and f"{item.get('titulo')}: {item['nota']}" in correccion_legada)
        if item.get('correcto') is False and (item.get('visibilidad') == 'subsanacion' or ('visibilidad' not in item and legado_comunicado)):
            nota = item.get('nota_subsanacion', '') if 'visibilidad' in item else item.get('nota', '')
            if nota:
                resultado.append({'archivo_id': item.get('archivo_id'), 'correcto': False, 'titulo': item.get('titulo'), 'nota': nota})
    return resultado


def comunicaciones(revisiones, correccion_legada=''):
    resultado = []
    for item in revisiones or []:
        for registro in [*(item.get('historial') or []), item]:
            if registro.get('visibilidad') == 'subsanacion' and registro.get('nota_subsanacion'):
                resultado.append({'archivo_id': item.get('archivo_id'), 'titulo': registro.get('titulo') or item.get('titulo'),
                                  'nota': registro['nota_subsanacion'], 'fecha': registro.get('fecha')})
        if 'visibilidad' not in item and item.get('nota') and f"{item.get('titulo')}: {item['nota']}" in correccion_legada:
            resultado.append({'archivo_id': item.get('archivo_id'), 'titulo': item.get('titulo'), 'nota': item['nota'], 'fecha': None})
    return resultado


def borrador_actual(registro):
    return (registro or {}).get('borrador') or {}


def guardar_borradores(actual, entradas, area, usuario, ids):
    por_id = {item['archivo_id']: dict(item) for item in (actual or []) if isinstance(item, dict) and 'archivo_id' in item}
    vistos = set()
    ahora = datetime.now(timezone.utc).isoformat()
    for entrada in entradas:
        ident = entrada.archivo_id
        if ident in vistos or ident not in ids:
            raise HTTPException(status_code=422, detail='Documento duplicado o no revisable')
        vistos.add(ident)
        item = por_id.get(ident, {'archivo_id': ident})
        anterior = borrador_actual(item)
        version = anterior.get('version', 0)
        if entrada.version != version:
            raise HTTPException(status_code=409, detail='La revisión cambió; recarga antes de guardar')
        nuevo = {'correcto': entrada.correcto, 'nota': entrada.nota.strip(), 'nota_subsanacion': entrada.nota_subsanacion.strip()}
        if all(anterior.get(k) == v for k, v in nuevo.items()) and anterior:
            continue
        historial = list(item.get('historial') or [])
        if anterior:
            historial.append(anterior)
        nuevo.update({'area': area, 'usuario_id': usuario, 'fecha': ahora, 'visibilidad': 'interna', 'version': version + 1})
        item['historial'] = historial
        item['borrador'] = nuevo
        por_id[ident] = item
    return list(por_id.values())


def finalizar(actual, marcas, area, usuario, subsanacion=False):
    anteriores = {item['archivo_id']: item for item in (actual or []) if isinstance(item, dict) and 'archivo_id' in item}
    ahora = datetime.now(timezone.utc).isoformat()
    resultado = []
    for marca in marcas:
        previo = anteriores.pop(marca['archivo_id'], {})
        historial = list(previo.get('historial') or [])
        if 'correcto' in previo:
            historial.append({k: v for k, v in previo.items() if k not in {'historial', 'borrador'}})
        if previo.get('borrador'):
            historial.append(previo['borrador'])
        marca.update({'area': area, 'usuario_id': usuario, 'fecha': ahora,
                      'visibilidad': 'subsanacion' if subsanacion and marca.get('correcto') is False else 'interna',
                      'historial': historial})
        resultado.append(marca)
    # Documentos de rondas anteriores pueden ya no estar en la revisión actual.
    resultado.extend(anteriores.values())
    return resultado
