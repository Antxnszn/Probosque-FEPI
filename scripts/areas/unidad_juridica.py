"""Prueba manual de Unidad Jurídica sobre expedientes ficticios locales."""
import argparse
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.comun.modelos import BASE, ROOT

PROGRAMAS = ('CC', 'PSA', 'RHF', 'PS', 'MFS')
OPERACIONES = {'borrador': ('PUT', 'revision-documental/borrador'),
               'dictamen': ('POST', 'dictamen-juridico')}
CLASES_LEGALES = {'fo_pb_501_llenado', 'fo_pb_502_llenado', 'identificacion', 'curp',
                  'comprobante', 'tenencia', 'carta_poder', 'acta_eleccion',
                  'acta_predio', 'acta_constitutiva'}


def operacion(metodo: str, url: str, identificador: int) -> str | None:
    if not local(url):
        return None
    for nombre, (verbo, sufijo) in OPERACIONES.items():
        if metodo == verbo and urlparse(url).path == f'/api/tramite/v1/solicitudes/{identificador}/{sufijo}':
            return nombre
    return None


def dictamen_verificado(fila: dict) -> bool:
    marca = fila.get('dictamen_juridico')
    if marca not in ('procedente', 'no_procedente') or fila.get('estado') == 'recibida':
        return False
    ids = {a['id'] for a in fila.get('formatos', []) or []}
    ids.update(a['id'] for a in fila.get('archivos', []) if a.get('clase') in CLASES_LEGALES)
    marcas = {a['archivo_id']: a for a in fila.get('revision_juridica', []) or []}
    if not ids or not ids <= marcas.keys() or not all(isinstance(marcas[i].get('correcto'), bool) for i in ids):
        return False
    if marca == 'procedente' and not all(marcas[i]['correcto'] for i in ids):
        return False
    return len(revision(fila)['fo_pb_505']) == 1



def local(url: str) -> bool:
    destino, base = urlparse(url), urlparse(BASE)
    return (destino.scheme, destino.netloc) == (base.scheme, base.netloc) and destino.hostname in ('localhost', '127.0.0.1', '::1')


def permite(metodo: str, url: str) -> bool:
    return local(url) and (metodo in ('GET', 'HEAD', 'OPTIONS') or (metodo == 'POST' and urlparse(url).path == '/api/tramite/v1/sesion'))


def consultar(identificador: int, token: str) -> dict:
    url = f'{BASE}/api/tramite/v1/solicitudes/{identificador}'
    if not local(url):
        raise RuntimeError('BASE debe apuntar a la instancia local.')
    req = Request(url, headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'})
    with urlopen(req, timeout=15) as respuesta:
        datos = json.load(respuesta)
    if not isinstance(datos, dict):
        raise RuntimeError('Respuesta de expediente inválida.')
    return datos


def identidad(fila: dict, args) -> None:
    if (fila.get('id') != args.id or fila.get('programa') != args.programa
            or (args.convocatoria_id is not None and fila.get('convocatoria_id') != args.convocatoria_id)
            or not re.fullmatch(rf'PREDIO FICTICIO {args.programa}-TEST-\d{{2}}', str(fila.get('nombre_predio') or '').strip(), re.I)):
        raise RuntimeError('El expediente no corresponde al caso ficticio seleccionado.')


def revision(fila: dict) -> dict:
    return {'estado': fila.get('estado'), 'dictamen_juridico': fila.get('dictamen_juridico'),
            'revision_juridica': fila.get('revision_juridica') or [],
            'fo_pb_505': sorted(a['id'] for a in fila.get('archivos', []) if a.get('clase') == 'fo_pb_505')}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--programa', choices=PROGRAMAS, default='CC')
    parser.add_argument('--convocatoria-id', type=int)
    parser.add_argument('--id', type=int, required=True)
    parser.add_argument('--correo', default='unidad_juridica@example.test')
    args = parser.parse_args()
    if args.id <= 0 or (args.convocatoria_id is not None and args.convocatoria_id <= 0):
        parser.error('Los identificadores deben ser positivos.')
    if not args.correo.lower().endswith('@example.test') or not local(BASE):
        parser.error('Solo cuentas ficticias en la instancia local.')
    carpeta = Path(ROOT) / 'evidencias' / args.programa / 'unidad_juridica' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    carpeta.mkdir(parents=True)
    resultado = {'programa': args.programa, 'convocatoria_id': args.convocatoria_id,
                 'solicitud_id': args.id, 'modo': 'manual', 'consulta_verificada': False,
                 'persistencia_verificada': False, 'estado_final': 'NOT_VERIFIED',
                 'resultados': [], 'capturas': [], 'escrituras_bloqueadas': [], 'operaciones': []}
    codigo = 1

    def registrar(estado, detalle):
        resultado['resultados'].append({'etapa': 'Revisión jurídica', 'estado': estado, 'detalle': detalle})
        print(f'[{estado}] {detalle}', flush=True)

    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False)
            try:
                context = browser.new_context(viewport={'width': 1440, 'height': 1100}, service_workers='block')

                control = {'editable': False, 'permiso': None, 'vence': 0.0,
                           'pendiente': None, 'dictamen_guardado': False, 'terminar': False}

                def ruta(route):
                    req = route.request
                    if permite(req.method, req.url):
                        return route.continue_()
                    nombre = operacion(req.method, req.url, args.id)
                    if (nombre and control['editable'] and not control['dictamen_guardado']
                            and control['pendiente'] is None and control['permiso'] == nombre
                            and time.monotonic() < control['vence']):
                        control['permiso'] = None
                        control['pendiente'] = nombre
                        return route.continue_()
                    if local(req.url):
                        resultado['escrituras_bloqueadas'].append({'metodo': req.method, 'ruta': urlparse(req.url).path})
                        return route.fulfill(status=403, content_type='application/json', body=json.dumps({'detail': 'Operación no autorizada para este expediente de prueba.'}))
                    return route.abort()

                def respuesta_operacion(r):
                    nombre = operacion(r.request.method, r.url, args.id)
                    if nombre is None or control['pendiente'] != nombre:
                        return
                    # Un 2xx confirma la respuesta; la persistencia se verifica aparte por GET.
                    resultado['operaciones'].append({'operacion': nombre, 'http': r.status})
                    if nombre == 'dictamen' and r.ok:
                        control['dictamen_guardado'] = True
                        control['editable'] = False
                    control['pendiente'] = None

                def fallo_operacion(req):
                    nombre = operacion(req.method, req.url, args.id)
                    if nombre and control['pendiente'] == nombre:
                        resultado['operaciones'].append({'operacion': nombre, 'error': 'Petición interrumpida; verificar persistencia antes de repetir.'})
                        control['pendiente'] = None
                        control['editable'] = False

                context.on('response', respuesta_operacion)
                context.on('requestfailed', fallo_operacion)
                context.route('**/*', ruta)
                page = context.new_page()
                page.set_default_timeout(10000)
                page.goto(BASE + '/tramite')
                page.get_by_role('heading', name='Soy personal', exact=True).click()
                page.locator('input[name=correo]').fill(args.correo)
                page.locator('input[name=password]').fill(CredencialesLocales.password())
                with page.expect_response(lambda r: r.request.method == 'POST' and local(r.url) and urlparse(r.url).path == '/api/tramite/v1/sesion') as respuesta:
                    page.get_by_role('button', name='Entrar', exact=True).click()
                r = respuesta.value
                if not r.ok or r.json().get('puesto') != 'unidad_juridica':
                    raise RuntimeError(f'Cuenta de Unidad Jurídica no confirmada: HTTP {r.status}.')
                page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")
                token = page.evaluate("localStorage.getItem('fepi_tramite_token')")
                fila = consultar(args.id, token)
                identidad(fila, args)
                resultado['convocatoria_id'] = fila['convocatoria_id']
                resultado['estado_inicial'] = fila.get('estado')
                antes = revision(fila)
                control['editable'] = fila.get('estado') == 'recibida' and not fila.get('dictamen_juridico') and not antes['fo_pb_505']
                resultado['dictamen_preexistente'] = bool(fila.get('dictamen_juridico'))
                if not control['editable'] and not resultado['dictamen_preexistente']:
                    raise RuntimeError('El expediente no admite dictamen jurídico o ya contiene un FO-PB-505 sin dictamen; revisar antes de escribir.')
                page.goto(f'{BASE}/tramite/solicitudes/{args.id}')
                page.get_by_role('heading', name='Formatos y documentación legal', exact=True).wait_for(timeout=15000)
                page.get_by_role('heading', name='Dictamen jurídico', exact=True).wait_for(timeout=15000)
                captura = carpeta / 'consulta_juridica.png'
                page.screenshot(path=str(captura), full_page=True)
                resultado['capturas'].append(str(captura))
                resultado['consulta_verificada'] = True

                def accion(source, nombre):
                    if source['page'] != page or source['frame'] != page.main_frame:
                        return False
                    if nombre == 'terminar':
                        if control['pendiente'] is not None:
                            return False
                        control['permiso'] = None
                        control['terminar'] = True
                        return True
                    if (nombre not in OPERACIONES or not control['editable']
                            or control['dictamen_guardado'] or control['pendiente'] is not None):
                        return False
                    control['permiso'] = nombre
                    control['vence'] = time.monotonic() + 5
                    return True

                page.expose_binding('accion_juridica_prueba', accion)
                page.evaluate(r'''() => {
                    let reentrada = false;
                    const acciones = {'Guardar borrador de revisión':'borrador', 'Registrar dictamen':'dictamen'};
                    document.addEventListener('click', e => {
                        const b = e.target.closest('button');
                        const nombre = b && acciones[b.textContent.trim()];
                        if (!nombre || reentrada) return;
                        e.preventDefault(); e.stopImmediatePropagation();
                        if (document.getElementById('juridica-confirmacion-prueba')) return;
                        const fondo = document.createElement('div');
                        fondo.id = 'juridica-confirmacion-prueba';
                        fondo.style.cssText = 'position:fixed;inset:0;background:#0009;display:grid;place-items:center;z-index:2147483647';
                        const caja = document.createElement('div');
                        caja.style.cssText = 'background:white;color:#173b2c;padding:24px;border-radius:8px;max-width:480px';
                        const texto = document.createElement('p');
                        texto.textContent = nombre === 'dictamen' ? '¿Registrar el dictamen de este expediente ficticio con las marcas que seleccionaste?' : '¿Guardar el borrador de revisión de este expediente ficticio?';
                        const cancelar = document.createElement('button'); cancelar.type = 'button'; cancelar.textContent = 'Cancelar';
                        const aceptar = document.createElement('button'); aceptar.type = 'button'; aceptar.textContent = 'Confirmar';
                        cancelar.style.cssText = aceptar.style.cssText = 'margin:8px;padding:10px';
                        cancelar.onclick = () => fondo.remove();
                        aceptar.onclick = async () => {
                            aceptar.disabled = true;
                            const permitido = await window.accion_juridica_prueba(nombre);
                            fondo.remove();
                            if (!permitido) { alert('Operación no disponible. Revisa el estado del expediente.'); return; }
                            reentrada = true; try { b.click(); } finally { reentrada = false; }
                        };
                        caja.append(texto,cancelar,aceptar); fondo.append(caja); document.body.append(fondo);
                    }, true);
                    const b = document.createElement('button');
                    b.type = 'button'; b.textContent = 'Terminar revisión';
                    b.style.cssText = 'position:fixed;right:20px;bottom:20px;z-index:2147483646;padding:12px;background:#214f3d;color:white;border:0;border-radius:6px;cursor:pointer';
                    b.onclick = async () => {
                        if (!(await window.accion_juridica_prueba('terminar'))) {
                            b.textContent = 'Guardado pendiente; vuelve a pulsar';
                        }
                    };
                    document.body.append(b);
                }''')
                print('Unidad Jurídica: revisa y marca los documentos manualmente. No se selecciona ni registra ningún dictamen automáticamente.', flush=True)
                print('Puedes guardar el borrador o registrar el dictamen con confirmación. Pulsa Terminar revisión después de recibir la respuesta.', flush=True)
                if resultado['dictamen_preexistente']:
                    print('Dictamen existente: solo consulta, no se sobrescribirá.', flush=True)
                while not control['terminar'] and not page.is_closed() and browser.is_connected():
                    try:
                        page.wait_for_timeout(250)
                    except Exception:
                        if browser.is_connected() and not page.is_closed():
                            raise
                if not page.is_closed() and browser.is_connected():
                    captura = carpeta / 'revision_juridica_final.png'
                    page.screenshot(path=str(captura), full_page=True)
                    resultado['capturas'].append(str(captura))
            finally:
                if browser.is_connected():
                    browser.close()
        actual = consultar(args.id, token)
        identidad(actual, args)
        resultado['estado_final'] = actual.get('estado')
        resultado['dictamen_juridico'] = actual.get('dictamen_juridico')
        resultado['sin_cambios_juridicos'] = revision(actual) == antes
        resultado['fo_pb_505'] = revision(actual)['fo_pb_505']
        resultado['revision_juridica'] = actual.get('revision_juridica') or []
        resultado['persistencia_verificada'] = dictamen_verificado(actual)
        if resultado['persistencia_verificada']:
            if resultado['dictamen_preexistente'] and not resultado['sin_cambios_juridicos']:
                raise RuntimeError('El dictamen preexistente cambió durante la consulta; revisar actividad concurrente.')
            if not resultado['dictamen_preexistente']:
                if not any(op.get('operacion') == 'dictamen' and 200 <= op.get('http', 0) < 300 for op in resultado['operaciones']):
                    raise RuntimeError('Existe dictamen en API, pero no se confirmó la respuesta del registro en esta prueba; revisar evidencia antes de repetir.')
                if actual.get('estado') != 'dictaminada_juridico':
                    raise RuntimeError('El estado final no corresponde al dictamen registrado.')
            registrar('PASS', f"Dictamen {actual['dictamen_juridico']} verificado; FO-PB-505 ID {resultado['fo_pb_505'][0]}.")
            codigo = 0
        else:
            if resultado['sin_cambios_juridicos']:
                registrar('NOT_VERIFIED', 'Consulta realizada sin registrar dictamen; el flujo no puede avanzar a Área Técnica.')
            else:
                registrar('NOT_VERIFIED', 'Revisión modificada, pero no se verificó un dictamen completo. Se conservan los datos guardados.')
    except KeyboardInterrupt:
        registrar('BLOCKED', 'Revisión interrumpida; verificar persistencia antes de repetir.')
    except Exception as exc:
        registrar('BLOCKED', str(exc) or type(exc).__name__)
    finally:
        datos = json.dumps(resultado, ensure_ascii=False, indent=2)
        (carpeta / 'resultado.json').write_text(datos, encoding='utf-8')
        destino = os.environ.get(f'{args.programa}_FLUJO_JURIDICA_RESULTADO') or os.environ.get('CC_FLUJO_JURIDICA_RESULTADO')
        if destino:
            path = Path(destino)
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(datos, encoding='utf-8')
        print(f'Evidencia: {carpeta}', flush=True)
    if codigo:
        raise SystemExit(codigo)


if __name__ == '__main__':
    main()
