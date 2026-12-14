"""Entrega del informe final ficticio desde la cuenta propietaria; confirmación manual."""
import argparse
import hashlib
import json
import os
import re
import subprocess
from datetime import datetime
from email import policy
from email.parser import BytesParser
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.comun.flujo import pdf_ficticio
from cc_automation.comun.modelos import BASE, ROOT

PROGRAMAS = ('CC', 'PSA', 'RHF', 'PS', 'MFS')


def local(url):
    u, b = urlparse(url), urlparse(BASE)
    return u.scheme in ('http', 'https') and u.hostname in ('localhost', '127.0.0.1', '::1') and (u.scheme, u.netloc) == (b.scheme, b.netloc)


def sql(db, consulta):
    compose = Path(ROOT).parent / 'infra/docker-compose.yml'
    r = subprocess.run(['docker', 'compose', '-f', str(compose), 'exec', '-T', 'db', 'psql', '-X', '-At', '-v', 'ON_ERROR_STOP=1', '-U', 'probosque', '-d', db, '-c', consulta], capture_output=True, text=True, check=True, timeout=25)
    return json.loads(r.stdout)


def propietario(args):
    filas = sql('fepi_expediente_digital', f"""SELECT COALESCE(json_agg(t), '[]'::json) FROM (
      SELECT s.id, s.cuenta_id, s.programa, s.convocatoria_id, s.nombre_predio, s.estado,
      (SELECT count(*) FROM solicitud d WHERE d.programa=s.programa AND d.convocatoria_id=s.convocatoria_id AND lower(trim(d.nombre_predio))=lower(trim(s.nombre_predio))) AS coincidencias
      FROM solicitud s WHERE s.id={int(args.id)}) t;""")
    if len(filas) != 1:
        raise RuntimeError('No existe expediente único.')
    fila = filas[0]
    identidad(fila, args)
    if fila['coincidencias'] != 1:
        raise RuntimeError('Escenario duplicado: no se permite escribir.')
    if fila['estado'] not in ('formalizada', 'cerrada'):
        raise RuntimeError('Se requiere contrato formalizado.')
    cuentas = sql('fepi_orquestador', f"""SELECT COALESCE(json_agg(t), '[]'::json) FROM (
      SELECT id, correo, clase, activo FROM cuenta WHERE id={int(fila['cuenta_id'])}) t;""")
    if len(cuentas) != 1 or cuentas[0]['clase'] != 'solicitante' or cuentas[0]['activo'] is not True:
        raise RuntimeError('Cuenta propietaria no activa o inválida.')
    correo = cuentas[0]['correo'].lower()
    if not re.fullmatch(rf'{args.programa.lower()}\.(?:propietario|poseedor|otro|sociedad|nucleoagrario)(?:\.\d+)?@example\.test', correo):
        raise RuntimeError('La cuenta propietaria no pertenece al catálogo ficticio del programa.')
    return fila, correo


def identidad(fila, args):
    if (fila.get('id') != args.id or fila.get('programa') != args.programa
        or (args.convocatoria_id is not None and fila.get('convocatoria_id') != args.convocatoria_id)
        or not re.fullmatch(rf'PREDIO FICTICIO {args.programa}-TEST-\d{{2}}', str(fila.get('nombre_predio') or '').strip(), re.I)):
        raise RuntimeError('Expediente incompatible con el escenario ficticio seleccionado.')


def consultar(args, token):
    url = f'{BASE}/api/tramite/v1/solicitudes/{args.id}'
    if not local(url):
        raise RuntimeError('BASE no es local.')
    with urlopen(Request(url, headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'}), timeout=15) as r:
        fila = json.load(r)
    identidad(fila, args)
    return fila


def documentos(fila):
    piezas = (fila.get('informe') or {}).get('archivos') or []
    if not piezas or any(not re.fullmatch(r'[a-zA-Z0-9_]+', str(p.get('clave', ''))) for p in piezas):
        raise RuntimeError('No hay piezas de informe válidas para el programa.')
    mapa = {p['clave']: p.get('documento_id') for p in piezas}
    if len(mapa) != len(piezas):
        raise RuntimeError('Claves de informe duplicadas.')
    return mapa


def clave_multipart(req):
    """Chromium puede omitir los bytes del archivo en la captura de red."""
    try:
        tipo = req.headers.get('content-type', '')
        if not tipo.startswith('multipart/form-data'):
            return None
        mensaje = BytesParser(policy=policy.default).parsebytes(('Content-Type: '+tipo+'\r\nMIME-Version: 1.0\r\n\r\n').encode() + (req.post_data_buffer or b''))
        for parte in mensaje.iter_parts():
            if parte.get_param('name', header='content-disposition') == 'clave':
                return parte.get_payload(decode=True).decode('utf-8')
    except (TypeError, ValueError, AttributeError):
        pass
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--programa', choices=PROGRAMAS, default='CC')
    parser.add_argument('--convocatoria-id', type=int)
    parser.add_argument('--id', type=int, required=True)
    args = parser.parse_args()
    if args.id <= 0 or (args.convocatoria_id is not None and args.convocatoria_id <= 0) or not local(BASE):
        parser.error('Identificadores positivos e instancia local requeridos.')
    carpeta = Path(ROOT) / 'evidencias' / args.programa / 'informe_beneficiario' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
    carpeta.mkdir(parents=True)
    resultado = {'programa': args.programa, 'solicitud_id': args.id, 'convocatoria_id': args.convocatoria_id, 'persistencia_verificada': False, 'resultados': [], 'capturas': [], 'escrituras_bloqueadas': []}
    codigo = 1
    def registrar(estado, detalle):
        resultado['resultados'].append({'etapa': 'Informe beneficiario', 'estado': estado, 'detalle': detalle})
        print(f'[{estado}] {detalle}', flush=True)
    try:
        fila_bd, correo = propietario(args)
        args.convocatoria_id = fila_bd['convocatoria_id']
        resultado['convocatoria_id'] = args.convocatoria_id
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=False)
            try:
                ctx = browser.new_context(viewport={'width': 1440, 'height': 1100}, service_workers='block')
                permiso = []
                pendientes = set()
                contenido = {}
                endpoint = f'/api/tramite/v1/solicitudes/{args.id}/informe'
                def ruta(route):
                    req = route.request
                    if not local(req.url):
                        return route.abort()
                    path = urlparse(req.url).path
                    if req.method in ('GET', 'HEAD', 'OPTIONS') or (req.method == 'POST' and path == '/api/tramite/v1/sesion'):
                        return route.continue_()
                    if req.method == 'POST' and path == endpoint:
                        clave = clave_multipart(req)
                        # Si el protocolo omite el multipart, se conserva el límite
                        # de solicitudes del formulario cuyos archivos se verificaron.
                        if permiso and req.headers.get('content-type', '').startswith('multipart/form-data') and clave in (None, permiso[0]):
                            clave = permiso.pop(0)
                            pendientes.discard(clave)
                            return route.continue_()
                    resultado['escrituras_bloqueadas'].append({'metodo': req.method, 'ruta': path})
                    return route.fulfill(status=403, content_type='application/json', body=json.dumps({'detail': 'Solo se permite entregar el PDF ficticio autorizado de este expediente.'}))
                ctx.route('**/*', ruta)
                page = ctx.new_page()
                page.set_default_timeout(10000)
                page.goto(BASE + '/tramite')
                page.get_by_role('heading', name='Soy solicitante', exact=True).click()
                page.get_by_role('button', name='Ya tengo cuenta', exact=True).click()
                page.locator('input[name=correo]').fill(correo)
                page.locator('input[name=password]').fill(CredencialesLocales.password())
                with page.expect_response(lambda r: local(r.url) and urlparse(r.url).path == '/api/tramite/v1/sesion' and r.request.method == 'POST') as respuesta:
                    page.get_by_role('button', name='Entrar', exact=True).click()
                if not respuesta.value.ok or respuesta.value.json().get('clase') != 'solicitante':
                    raise RuntimeError('No se confirmó la sesión del beneficiario.')
                page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")
                token = page.evaluate("localStorage.getItem('fepi_tramite_token')")
                fila = consultar(args, token)
                if fila.get('cuenta_id') != fila_bd['cuenta_id'] or not (fila.get('contrato') or {}).get('formalizado'):
                    raise RuntimeError('Propietario o contrato no coinciden.')
                antes = documentos(fila)
                pendientes.update(k for k, v in antes.items() if not v)
                if pendientes and (fila.get('cierre') or {}).get('tipo'):
                    raise RuntimeError('Expediente cerrado: no se modificará.')
                page.goto(BASE + '/tramite/expediente')
                titulo = 'Informe final · ' + fila['nombre_predio']
                heading = page.get_by_role('heading', name=titulo, exact=True)
                heading.wait_for(timeout=15000)
                seccion = page.locator('section.bloque').filter(has=heading)
                if seccion.count() != 1:
                    raise RuntimeError('No se identificó una sección única del informe.')
                seccion.evaluate("e => e.setAttribute('data-prueba-informe','1')")
                for clave in antes:
                    if clave not in pendientes: continue
                    archivo = carpeta / f'INFORME_{clave.upper()}_FICTICIO.pdf'
                    pdf_ficticio(archivo)
                    contenido[clave] = archivo.read_bytes()
                    seccion.locator(f'input[type=file][name="{clave}"]').set_input_files(str(archivo))
                captura = carpeta / 'informe_preparado.png'
                page.screenshot(path=str(captura), full_page=True)
                resultado['capturas'].append(str(captura))
                terminado = {'valor': False}
                def autorizar(source, archivos):
                    if source['page'] != page or source['frame'] != page.main_frame or not isinstance(archivos, list) or not archivos:
                        return False
                    claves = [a.get('clave') for a in archivos]
                    if len(set(claves)) != len(claves) or not set(claves) <= pendientes or permiso:
                        return False
                    actuales = documentos(consultar(args, token))
                    for a in archivos:
                        k = a['clave']
                        if actuales.get(k) or a.get('sha256') != hashlib.sha256(contenido[k]).hexdigest():
                            return False
                    permiso.extend(claves)
                    return True
                page.expose_binding('prueba_informe_autorizar', autorizar)
                page.expose_binding('prueba_informe_terminar', lambda source: terminado.update(valor=True))
                page.evaluate('''() => {
                  let autorizado=false;
                  document.addEventListener('submit', e => {
                    if (!e.target.closest('[data-prueba-informe]') || autorizado) return;
                    e.preventDefault(); e.stopImmediatePropagation();
                    const form=e.target;
                    const claves=[...form.querySelectorAll('input[type=file]')].filter(x=>x.files.length).map(x=>x.name);
                    if (!claves.length || document.getElementById('prueba-modal')) return;
                    const modal=document.createElement('div'); modal.id='prueba-modal';
                    modal.style.cssText='position:fixed;inset:0;background:#0008;z-index:2147483647;display:grid;place-items:center';
                    const caja=document.createElement('div'); caja.style.cssText='background:white;color:#173b2c;padding:24px;border-radius:8px;max-width:460px';
                    const texto=document.createElement('p'); texto.textContent='¿Entregar el informe ficticio de este expediente? No tiene validez oficial.';
                    const no=document.createElement('button'); no.type='button'; no.textContent='Cancelar'; no.onclick=()=>modal.remove();
                    const si=document.createElement('button'); si.type='button'; si.textContent='Confirmar';
                    si.onclick=async()=>{
                      modal.remove();
                      const archivos=[];
                      for(const input of form.querySelectorAll('input[type=file]')){
                        if(!input.files.length) continue;
                        const hash=await crypto.subtle.digest('SHA-256',await input.files[0].arrayBuffer());
                        archivos.push({clave:input.name,sha256:[...new Uint8Array(hash)].map(b=>b.toString(16).padStart(2,'0')).join('')});
                      }
                      if(await window.prueba_informe_autorizar(archivos)){autorizado=true;try{form.requestSubmit();}finally{autorizado=false;}}
                      else {const aviso=document.createElement('p');aviso.textContent='Operación bloqueada: usa solo los PDF ficticios preparados.';aviso.style.color='red';form.prepend(aviso);}
                    };
                    caja.append(texto,no,si);modal.append(caja);document.body.append(modal);
                  },true);
                  const b=document.createElement('button');b.type='button';b.textContent='Terminar informe';b.style.cssText='position:fixed;right:20px;bottom:20px;z-index:2147483646;padding:12px;background:#214f3d;color:white;border:0;border-radius:6px';b.onclick=()=>window.prueba_informe_terminar();document.body.append(b);
                }''')
                print('Informe preparado. Pulsa Guardar informe, confirma y espera a que aparezca Ver archivo. Luego pulsa Terminar informe o cierra Chromium.', flush=True)
                if not pendientes:
                    print('Informe ya existente: consulta sin sobrescritura.', flush=True)
                while not terminado['valor'] and not page.is_closed() and browser.is_connected():
                    try:
                        page.wait_for_timeout(250)
                    except Exception:
                        if browser.is_connected() and not page.is_closed(): raise
                permiso.clear()
            finally:
                if browser.is_connected(): browser.close()
        actual = consultar(args, token)
        despues = documentos(actual)
        if set(antes) != set(despues) or any(v and despues[k] != v for k,v in antes.items()):
            raise RuntimeError('Cambios inesperados en las piezas preexistentes.')
        resultado.update({'estado_final': actual.get('estado'), 'informe_final': actual.get('informe'), 'documentos_antes': antes, 'documentos_despues': despues})
        if not all(despues.values()):
            raise RuntimeError('Informe incompleto: faltan documentos persistidos. Repite la etapa para completar únicamente los faltantes.')
        resultado['persistencia_verificada'] = True
        registrar('PASS', 'Informe final completo y confirmado mediante API; documentos existentes conservados.')
        codigo = 0
    except KeyboardInterrupt:
        registrar('BLOCKED', 'Interrumpido; verificar datos parciales al repetir.')
    except Exception as exc:
        registrar('BLOCKED', str(exc) or type(exc).__name__)
    finally:
        datos = json.dumps(resultado, ensure_ascii=False, indent=2)
        (carpeta/'resultado.json').write_text(datos, encoding='utf-8')
        destino = os.environ.get(f'{args.programa}_FLUJO_INFORME_BENEFICIARIO_RESULTADO') or os.environ.get('CC_FLUJO_INFORME_BENEFICIARIO_RESULTADO')
        if destino:
            path=Path(destino); path.parent.mkdir(parents=True, exist_ok=True); path.write_text(datos, encoding='utf-8')
        print(f'Evidencia: {carpeta}', flush=True)
    if codigo: raise SystemExit(codigo)


if __name__ == '__main__':
    main()
