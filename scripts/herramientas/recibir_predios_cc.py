#!/usr/bin/env python3
"""Recepción simulada CC, commit 689007b. Python >=3.10, sin dependencias.
Usar solo en la instalación local de pruebas y con documentos ficticios.
Sin --aplicar, muestra la selección sin efectuar recepciones.
"""
import argparse
from datetime import date
from getpass import getpass
import json
import os
import sys
import unicodedata
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

EXCLUIR = {'fo_pb_501_preliminar', 'fo_pb_501_llenado', 'fo_pb_502_llenado', 'acuse', 'acuse_recepcion', 'evidencia_visita', 'informe_visita_diagnostico', 'informe_visita_acta', 'minuta_visita', 'comprobante_visita'}

class SinRedireccion(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def normalizar(s):
    return ''.join(c for c in unicodedata.normalize('NFKD', str(s or '')) if not unicodedata.combining(c)).casefold()


def ficticio(fila):
    nombre = normalizar(fila.get('nombre_predio'))
    return any(p in nombre for p in ('ficticio', 'ficticia', 'cc-test', 'demo-predio', 'predio de prueba'))


class API:
    def __init__(self, puerto):
        self.base = f'http://127.0.0.1:{puerto}/api/tramite/v1'
        self.token = None
        self.opener = build_opener(ProxyHandler({}), SinRedireccion())

    def pedir(self, metodo, ruta, cuerpo=None):
        headers = {'Accept': 'application/json'}
        if self.token:
            headers['Authorization'] = f'Bearer {self.token}'
        datos = None
        if cuerpo is not None:
            headers['Content-Type'] = 'application/json'
            datos = json.dumps(cuerpo).encode('utf-8')
        try:
            with self.opener.open(Request(self.base + ruta, data=datos, headers=headers, method=metodo), timeout=90) as r:
                return json.load(r)
        except HTTPError as e:
            try:
                detalle = json.loads(e.read()).get('detail', 'Error HTTP')
            except (ValueError, AttributeError):
                detalle = 'Respuesta no JSON'
            raise RuntimeError(f'{metodo} {ruta}: HTTP {e.code}: {detalle}') from None
        except (URLError, TimeoutError) as e:
            raise RuntimeError(f'{metodo} {ruta}: {e}; comprueba el estado antes de reintentar') from None


def marcas(fila):
    ids = [0] + [a['id'] for a in fila['archivos'] if a['clase'] not in EXCLUIR]
    if len(ids) != len(set(ids)) or len(ids) < 2:
        raise ValueError('No hay documentos revisables suficientes o hay IDs duplicados')
    if not fila.get('tiene_poligono'):
        raise ValueError('El predio no tiene polígono')
    previas = {r['archivo_id']: r for r in fila.get('revision_delegacion') or []}
    salida = []
    for ident in ids:
        previa = previas.get(ident, {})
        borrador = previa.get('borrador') or {}
        # No sobreescribir un rechazo vigente ni una subsanación manual.
        if borrador.get('correcto', previa.get('correcto')) is False:
            raise ValueError(f'Apartado {ident} marcado No aprobado; requiere revisión manual')
        salida.append({'archivo_id': ident, 'correcto': True,
                       'nota': borrador.get('nota', previa.get('nota', '')) or '',
                       'nota_subsanacion': borrador.get('nota_subsanacion', previa.get('nota_subsanacion', '')) or '',
                       'version': borrador.get('version', 0)})
    return salida


def argumentos():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--correo', default=os.environ.get('FEPI_CORREO_DELEGACION', 'delegacion01@example.test'))
    p.add_argument('--port', type=int, default=8080)
    p.add_argument('--delegacion', default='Toluca')
    p.add_argument('--ids', type=int, nargs='+', help='IDs de solicitudes específicas; sin esto, todos los predios ficticios CC enviados de la delegación')
    p.add_argument('--fecha-visita', type=date.fromisoformat, help='Fecha simulada YYYY-MM-DD, requerida al aplicar')
    p.add_argument('--aplicar', action='store_true', help='Registrar recepción de los expedientes ficticios seleccionados')
    a = p.parse_args()
    if not 1 <= a.port <= 65535:
        p.error('Puerto inválido')
    if a.aplicar and not a.fecha_visita:
        p.error('--aplicar requiere --fecha-visita YYYY-MM-DD')
    return a


def main():
    a = argumentos()
    api = API(a.port)
    from cc_automation.comun.credenciales import CredencialesLocales
    password = CredencialesLocales.password()
    cuenta = api.pedir('POST', '/sesion', {'correo': a.correo, 'password': password, 'clase': 'personal'})
    if cuenta.get('puesto') != 'delegacion' or normalizar(cuenta.get('delegacion')) != normalizar(a.delegacion) or cuenta.get('activo') is not True:
        raise RuntimeError('La cuenta no es personal activo de la delegación solicitada')
    api.token = cuenta['token']
    if a.aplicar:
        hoy = date.fromisoformat(api.pedir('GET', '/fecha-operacion')['valor'])
        if a.fecha_visita < hoy:
            raise RuntimeError(f'Fecha de visita anterior a la fecha operativa {hoy}')
    filas = api.pedir('GET', '/solicitudes')
    seleccion = [f for f in filas if f.get('programa') == 'CC' and normalizar(f.get('delegacion')) == normalizar(a.delegacion) and ficticio(f) and (a.ids is None or f['id'] in a.ids)]
    if a.ids:
        omitidos = set(a.ids) - {f['id'] for f in seleccion}
        if omitidos:
            print(f'[OMITIDOS] IDs no visibles o fuera del alcance ficticio CC: {sorted(omitidos)}')
    candidatos = sorted([f for f in seleccion if f.get('estado') == 'enviada'], key=lambda f: f['id'])
    for f in seleccion:
        if f.get('estado') != 'enviada':
            print(f"[OMITIDO] ID {f['id']} | {f['nombre_predio']} | {f['estado']}")
    print(f'Delegación {a.delegacion} | CC | {len(candidatos)} enviados | ' + ('APLICAR' if a.aplicar else 'VISTA PREVIA'))
    recibidos = fallos = 0
    for f in candidatos:
        ident = f['id']
        ruta = f'/solicitudes/{ident}'
        try:
            actual = api.pedir('GET', ruta)
            if actual.get('estado') != 'enviada' or not ficticio(actual) or actual.get('programa') != 'CC' or normalizar(actual.get('delegacion')) != normalizar(a.delegacion):
                print(f'[OMITIDO] ID {ident}: cambió el estado o alcance')
                continue
            documentos = marcas(actual)
            print(f"[LISTO] ID {ident} | {actual['nombre_predio']} | {len(documentos)-1} documentos + predio")
            if not a.aplicar:
                continue
            api.pedir('POST', ruta + '/comprobante', {'fecha_visita': a.fecha_visita.isoformat(), 'observaciones': 'Recepción documental simulada para QA CC. Documentos y predio ficticios; visita aún no realizada.', 'documentos': documentos})
            resultado = api.pedir('GET', ruta)
            if resultado.get('estado') != 'recibida' or not resultado.get('folio'):
                raise RuntimeError('No se confirmó estado recibida y folio; revisar expediente')
            print(f"[OK] ID {ident} | {resultado['folio']} | recibida | visita pendiente de realizar")
            recibidos += 1
        except (RuntimeError, ValueError, KeyError, TypeError) as e:
            print(f'[ERROR] ID {ident}: {e}', file=sys.stderr)
            fallos += 1
    print(f'Recepciones confirmadas: {recibidos}; errores: {fallos}. No se realizan visitas ni dictámenes.')
    if not a.aplicar:
        print('Vista previa: no se registraron recepciones. Usa --aplicar y --fecha-visita para ejecutarlas.')
    return int(fallos > 0)


if __name__ == '__main__':
    try:
        sys.exit(main())
    except (RuntimeError, ValueError, KeyError, TypeError) as e:
        print(f'[ERROR] {e}', file=sys.stderr)
        sys.exit(1)
