"""Operaciones sobre las revisiones documentales existentes en JSON."""

from datetime import datetime, timezone

from app.contratos.solicitudes import MarcaDocumento
from app.general.errores import Conflicto, DatoInvalido
from app.infraestructura.modelos import Solicitud
from app.infraestructura.documentos.formato_llenado import CLASES as CLASES_LLENADO
from app.infraestructura.persistencia.nombres import titulo_de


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
            raise DatoInvalido('Documento duplicado o no revisable')
        vistos.add(ident)
        item = por_id.get(ident, {'archivo_id': ident})
        anterior = borrador_actual(item)
        version = anterior.get('version', 0)
        if entrada.version != version:
            raise Conflicto('La revisión cambió; recarga antes de guardar')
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


CLASES_JURIDICAS = {
    "fo_pb_501_llenado", "fo_pb_502_llenado",
    "identificacion", "curp", "comprobante", "tenencia",
    "carta_poder", "acta_eleccion", "acta_predio", "acta_constitutiva",
}


def ids_juridicos(fila: Solicitud) -> set[int]:
    return {documento.id for documento in fila.documentos if documento.clase in CLASES_JURIDICAS}


def revision(fila: Solicitud, marcas: list[MarcaDocumento], mensaje_incorrecto: str = "", omitir: set[str] | None = None, solo_juridico: bool = False) -> list[dict]:
    if solo_juridico:
        return revision_juridica(fila, marcas, mensaje_incorrecto)
    predios = [marca for marca in marcas if marca.archivo_id == 0]
    documentos = [marca for marca in marcas if marca.archivo_id != 0]
    if len(predios) != 1:
        raise DatoInvalido("Falta marcar el predio")
    predio = predios[0]
    nota_predio = predio.nota.strip()
    if not predio.correcto and not nota_predio:
        raise DatoInvalido("Escribe las observaciones del predio")
    if mensaje_incorrecto and not predio.correcto:
        raise DatoInvalido(mensaje_incorrecto)
    guardadas = [
        {
            "archivo_id": 0,
            "correcto": predio.correcto,
            "nota": nota_predio,
            "nota_subsanacion": predio.nota_subsanacion.strip(),
            "titulo": "Predio",
        }
    ]
    if not fila.documentos:
        if documentos:
            raise DatoInvalido("Falta marcar cada documento")
        return guardadas
    fuera = {"fo_pb_501_preliminar", "evidencia_visita", "informe_visita_diagnostico", "informe_visita_acta", "minuta_visita", "comprobante_visita", "acuse", "acuse_recepcion", *CLASES_LLENADO, *(omitir or set())}
    ids = {documento.id for documento in fila.documentos if documento.clase not in fuera}
    if len(documentos) != len(ids) or {marca.archivo_id for marca in documentos} != ids:
        raise DatoInvalido("Falta marcar cada documento")
    personas = {persona.id: persona for persona in fila.personas}
    for marca in documentos:
        nota = marca.nota.strip()
        if not marca.correcto and not nota:
            raise DatoInvalido("Escribe las observaciones del documento")
        if mensaje_incorrecto and not marca.correcto:
            raise DatoInvalido(mensaje_incorrecto)
        documento = next(item for item in fila.documentos if item.id == marca.archivo_id)
        guardadas.append(
            {
                "archivo_id": marca.archivo_id,
                "correcto": marca.correcto,
                "nota": nota,
                "nota_subsanacion": marca.nota_subsanacion.strip(),
                "titulo": documento.titulo or titulo_de(documento, personas),
            }
        )
    return guardadas


def revision_juridica(fila: Solicitud, marcas: list[MarcaDocumento], mensaje_incorrecto: str) -> list[dict]:
    documentos = [marca for marca in marcas if marca.archivo_id > 0]
    ids = ids_juridicos(fila)
    if {marca.archivo_id for marca in documentos} != ids:
        raise DatoInvalido("Falta marcar la documentación legal")
    personas = {persona.id: persona for persona in fila.personas}
    guardadas = []
    for marca in documentos:
        nota = marca.nota.strip()
        if not marca.correcto and not nota:
            raise DatoInvalido("Escribe las observaciones del documento")
        if mensaje_incorrecto and not marca.correcto:
            raise DatoInvalido(mensaje_incorrecto)
        documento = next(item for item in fila.documentos if item.id == marca.archivo_id)
        if documento.clase not in CLASES_JURIDICAS:
            raise DatoInvalido("Ese documento no forma parte del dictamen jurídico")
        guardadas.append({
            "archivo_id": marca.archivo_id,
            "correcto": marca.correcto,
            "nota": nota,
            "nota_subsanacion": marca.nota_subsanacion.strip(),
            "titulo": documento.titulo or titulo_de(documento, personas),
        })
    return guardadas


def comprobar_versiones(actual, marcas):
    borradores = {x.get('archivo_id'): x.get('borrador') or {} for x in (actual or [])}
    if any(marca.version != borradores.get(marca.archivo_id, {}).get('version', 0) for marca in marcas):
        raise Conflicto('La revisión cambió; recarga antes de finalizar')



def texto_correccion(general: str, marcas: list[dict]) -> str:
    lineas = [general.strip()] if general.strip() else []
    lineas.extend(f"{marca['titulo']}: {marca['nota_subsanacion']}" for marca in marcas if not marca["correcto"] and marca.get('nota_subsanacion'))
    return "\n".join(lineas).strip()


