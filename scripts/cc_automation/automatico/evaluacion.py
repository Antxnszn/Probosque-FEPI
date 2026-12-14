"""Evaluación headless de un expediente sintético existente (sin publicación colectiva)."""
import argparse
import json
import subprocess
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright
from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.comun.cuentas_programa import CUENTAS_POR_PROGRAMA
from cc_automation.comun.modelos import BASE, ROOT
from cc_automation.comun.flujo import pdf_ficticio
from cc_automation.comun.registro_solicitante import api_get

PROGRAMAS = ('CC', 'PSA', 'RHF', 'PS', 'MFS')
ETAPAS = {'juridica': ('unidad_juridica', 'dictamen-juridico'),
          'tecnica': ('area_tecnica', 'dictamen-tecnico'),
          'comite': ('comite', 'resolucion')}
LEGALES = {'fo_pb_501_llenado', 'fo_pb_502_llenado', 'identificacion', 'curp', 'comprobante',
           'tenencia', 'carta_poder', 'acta_eleccion', 'acta_predio', 'acta_constitutiva'}
AVANZADOS = {'resuelta', 'formalizada', 'seguimiento', 'cerrada', 'archivada'}


class Bloqueo(RuntimeError):
    pass


def identidad(fila, programa, ident, convocatoria):
    if (fila.get('id') != ident or fila.get('programa') != programa or
            fila.get('convocatoria_id') != convocatoria or
            str(fila.get('nombre_predio') or '').strip().upper() != f'PREDIO FICTICIO {programa}-TEST-01'):
        raise Bloqueo('El detalle no corresponde al escenario base propietario autorizado.')


def verificar_cuenta(fila, programa):
    cuenta_id = fila.get('cuenta_id')
    if type(cuenta_id) is not int or cuenta_id <= 0:
        raise Bloqueo('No se pudo verificar la cuenta propietaria del expediente.')
    correo = next(c.correo for c in CUENTAS_POR_PROGRAMA[programa] if c.tipo == 'propietario')
    compose = Path(ROOT).parent / 'infra' / 'docker-compose.yml'
    sql = ("SELECT json_build_object('correo',correo,'clase',clase,'activo',activo) "
           f"FROM cuenta WHERE id = {cuenta_id};")
    proc = subprocess.run(['docker','compose','-f',str(compose),'exec','-T','db','psql',
                           '-X','-v','ON_ERROR_STOP=1','-U','probosque','-d','fepi_orquestador','-At','-c',sql],
                          cwd=Path(ROOT).parent, capture_output=True, text=True, timeout=12)
    if proc.returncode:
        raise Bloqueo('No se pudo verificar la titularidad en la BD local (lectura).')
    try:
        cuenta = json.loads(proc.stdout)
    except ValueError:
        raise Bloqueo('La cuenta titular no es verificable.') from None
    if cuenta != {'correo': correo, 'clase': 'solicitante', 'activo': True}:
        raise Bloqueo('La cuenta no es la cuenta ficticia base propietaria del programa.')
    # Los valores interpolados pertenecen a una lista cerrada, no a entradas libres.
    sql = ("SELECT count(*) FROM solicitud WHERE programa = '" + programa + "' "
           "AND upper(btrim(nombre_predio)) = 'PREDIO FICTICIO " + programa + "-TEST-01';")
    proc = subprocess.run(['docker','compose','-f',str(compose),'exec','-T','db','psql',
                           '-X','-v','ON_ERROR_STOP=1','-U','probosque','-d','fepi_expediente_digital','-At','-c',sql],
                          cwd=Path(ROOT).parent, capture_output=True, text=True, timeout=12)
    if proc.returncode or proc.stdout.strip() != '1':
        raise Bloqueo('El escenario base no es único en la BD local.')


def legal_ids(fila):
    return {x['id'] for x in (fila.get('formatos') or [])} | {
        x['id'] for x in (fila.get('archivos') or []) if x.get('clase') in LEGALES}


def verificado(fila, etapa):
    archivos = fila.get('archivos') or []
    if etapa == 'juridica':
        ids = legal_ids(fila)
        marcas = {x['archivo_id']: x.get('correcto') for x in (fila.get('revision_juridica') or [])}
        return bool(ids and fila.get('dictamen_juridico') == 'procedente' and
                    fila.get('estado') != 'recibida' and all(marcas.get(i) is True for i in ids) and
                    sum(a.get('clase') == 'fo_pb_505' for a in archivos) == 1)
    if etapa == 'tecnica':
        return bool(fila.get('dictamen_tecnico') == 'factible' and
                    fila.get('estado') in AVANZADOS | {'dictaminada_tecnico'} and
                    any(a.get('clase') == 'dictamen_tecnico' for a in archivos) and
                    (fila.get('dictamen_superficie') or {}).get('superficie_factible'))
    resolucion = fila.get('resolucion') or {}
    return bool(fila.get('estado') in AVANZADOS and resolucion.get('resultado') == 'aprobada' and resolucion.get('documento_id'))


def superficie(fila):
    val = fila.get('validacion_superficie') or {}
    datos = fila.get('datos_tecnicos') or {}
    valores = [x for x in (val.get('comprobada'), val.get('declarada'), datos.get('superficie_total')) if x is not None and str(x).strip()]
    try:
        valores = [Decimal(str(x)) for x in valores]
    except (InvalidOperation, ValueError):
        raise Bloqueo('Superficie inválida.') from None
    if not valores or any(not x.is_finite() or x <= 0 for x in valores):
        raise Bloqueo('No existe superficie positiva verificable.')
    if fila.get('programa') != 'MFS' and not val.get('comprobada'):
        raise Bloqueo('La visita no tiene superficie comprobada.')
    return str(min(valores))


def precondicion(fila, etapa):
    if etapa == 'juridica':
        if fila.get('dictamen_juridico') or fila.get('estado') != 'recibida':
            raise Bloqueo('No se sobrescribirá un dictamen existente ni se reabrirá el expediente.')
        if not legal_ids(fila):
            raise Bloqueo('No hay documentación legal verificable.')
        if fila.get('programa') != 'MFS' and (fila.get('informe_visita') or {}).get('estado') != 'finalizado':
            raise Bloqueo('Finaliza el informe de visita antes del dictamen jurídico automático.')
    elif etapa == 'tecnica':
        if fila.get('dictamen_tecnico') or fila.get('estado') != 'dictaminada_juridico' or fila.get('dictamen_juridico') != 'procedente':
            raise Bloqueo('Área Técnica exige dictamen jurídico procedente y ningún dictamen técnico previo.')
        superficie(fila)
    else:
        if (fila.get('resolucion') or fila.get('estado') != 'dictaminada_tecnico' or
                fila.get('dictamen_juridico') != 'procedente' or fila.get('dictamen_tecnico') != 'factible' or
                'aprobada' not in (fila.get('resultados_permitidos') or [])):
            raise Bloqueo('Comité exige dictámenes favorables, aprobación permitida y ninguna resolución previa.')


def ejecutar(programa, etapa, ident, convocatoria, carpeta, autorizado=False):
    base = urlparse(BASE)
    if programa not in PROGRAMAS or ident <= 0 or convocatoria <= 0 or base.scheme != 'http' or base.hostname not in ('localhost','127.0.0.1','::1'):
        return {'estado':'BLOCKED','detalle':'Contexto local o programa no autorizado.'}
    carpeta.mkdir(parents=True, exist_ok=True)
    puesto, sufijo = ETAPAS[etapa]
    prefijo = '/comite/solicitudes' if etapa == 'comite' else '/solicitudes'
    detalle = f'{prefijo}/{ident}'
    operacion = f'/api/tramite/v1{detalle}/{sufijo}'
    control = {'armado':False,'enviado':False}
    http = []
    evidencia = ''
    page = None
    try:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                page = browser.new_page(viewport={'width':1440,'height':1000}, service_workers='block')
                page.set_default_timeout(10000)
                def ruta(route):
                    req = route.request
                    dst = urlparse(req.url)
                    if (dst.scheme,dst.netloc) != (base.scheme,base.netloc):
                        return route.abort()
                    if req.method in ('GET','HEAD','OPTIONS'):
                        return route.continue_()
                    if req.method == 'POST' and dst.path == '/api/tramite/v1/sesion':
                        return route.continue_()
                    if req.method == 'POST' and dst.path == operacion and control['armado'] and not control['enviado'] and autorizado:
                        control['enviado'] = True
                        return route.continue_()
                    return route.abort()
                page.route('**/*',ruta)
                page.on('response',lambda r: http.append({'status':r.status,'path':urlparse(r.url).path}) if r.status >= 400 or (r.request.method == 'POST' and urlparse(r.url).path == operacion) else None)
                page.goto(BASE+'/tramite')
                page.get_by_role('heading',name='Soy personal',exact=True).click()
                page.locator('input[name=correo]').fill(puesto+'@example.test')
                page.locator('input[name=password]').fill(CredencialesLocales.password())
                with page.expect_response(lambda r:r.request.method=='POST' and urlparse(r.url).path=='/api/tramite/v1/sesion') as pending:
                    page.get_by_role('button',name='Entrar',exact=True).click()
                r = pending.value
                if not r.ok or r.json().get('puesto') != puesto:
                    raise Bloqueo(f'Inicio de sesión del rol no confirmado (HTTP {r.status}).')
                page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")
                fila = api_get(page,detalle)
                identidad(fila,programa,ident,convocatoria)
                verificar_cuenta(fila,programa)
                if verificado(fila,etapa):
                    return {'estado':'REUSED','detalle':'Operación favorable existente, comprobada mediante API; sin escritura.','http':http}
                if not autorizado:
                    raise Bloqueo('Operación persistente no autorizada.')
                precondicion(fila,etapa)
                destino = f'/tramite/comite/{ident}#resolucion' if etapa == 'comite' else f'/tramite/solicitudes/{ident}'
                page.goto(BASE+destino)
                if etapa == 'juridica':
                    form = page.locator('form.bloque').filter(has=page.get_by_role('heading',name='Dictamen jurídico',exact=True))
                    form.wait_for()
                    docs = page.locator('li.doc-fila').filter(has=page.get_by_role('button',name='Válido',exact=True))
                    if docs.count() != len(legal_ids(fila)):
                        raise Bloqueo('Las marcas legales de la interfaz no coinciden con la API.')
                    for i in range(docs.count()):
                        docs.nth(i).get_by_role('button',name='Válido',exact=True).click()
                    form.get_by_role('radio',name='Procedente',exact=True).check()
                    boton = form.get_by_role('button',name='Registrar dictamen',exact=True)
                elif etapa == 'tecnica':
                    form = page.locator('form.bloque').filter(has=page.get_by_role('heading',name='Dictamen técnico',exact=True))
                    form.wait_for()
                    ha = superficie(fila)
                    form.get_by_label('Superficie técnicamente factible (ha)',exact=True).fill(ha)
                    if programa == 'MFS':
                        # Escenario sintético propietario: supuestos explícitos de gabinete.
                        form.get_by_label('Superficie arbolada factible (ha)',exact=True).fill(ha)
                        form.get_by_label('ANP federal',exact=True).select_option('no')
                        form.get_by_label('El aprovechamiento está permitido',exact=True).select_option('si')
                        form.get_by_label('Sobreposición con otro predio o programa',exact=True).select_option('no')
                    form.get_by_role('radio',name='Factible',exact=True).check()
                    boton = form.get_by_role('button',name='Registrar dictamen',exact=True)
                else:
                    form = page.locator('#resolucion form')
                    form.wait_for()
                    form.locator('input[name=resultado][value=aprobada]').check()
                    form.locator('input[name=numero_sesion]').fill(f'SESION FICTICIA {programa} PRUEBA')
                    form.locator('input[name=acuerdo]').fill(f'ACUERDO FICTICIO {programa}-{ident}')
                    fecha = api_get(page,'/fecha-operacion')['valor']
                    form.locator('input[name=fecha_resolucion]').fill(fecha)
                    pdf = carpeta/'ACUERDO_FICTICIO_SIN_VALIDEZ.pdf'
                    pdf_ficticio(pdf)
                    form.locator('input[name=archivo]').set_input_files(str(pdf))
                    form.locator('textarea[name=motivo]').fill('PRUEBA DE SOFTWARE: resolución sintética sin validez oficial.')
                    form.locator('textarea[name=observaciones]').fill('Datos de prueba; no representa una sesión real.')
                    boton = form.get_by_role('button',name='Registrar resolución',exact=True)
                # Vuelve a verificar el mismo expediente inmediatamente antes de una única escritura.
                actual = api_get(page,detalle)
                identidad(actual,programa,ident,convocatoria)
                precondicion(actual,etapa)
                if actual.get('cuenta_id') != fila.get('cuenta_id') or (etapa=='juridica' and legal_ids(actual)!=legal_ids(fila)):
                    raise Bloqueo('Cambió la identidad o documentación durante la prueba.')
                if etapa=='tecnica' and superficie(actual)!=superficie(fila):
                    raise Bloqueo('Cambió la superficie durante la prueba.')
                evidencia = str(carpeta/'antes.png')
                page.screenshot(path=evidencia,full_page=True)
                control['armado'] = True
                with page.expect_response(lambda r:r.request.method=='POST' and urlparse(r.url).path==operacion) as pending:
                    boton.click()
                control['armado'] = False
                if not pending.value.ok:
                    raise Bloqueo(f'Operación rechazada (HTTP {pending.value.status}); consultar evidencia, sin reintento.')
                actual = api_get(page,detalle)
                identidad(actual,programa,ident,convocatoria)
                if not verificado(actual,etapa):
                    return {'estado':'FAIL','detalle':'La respuesta fue exitosa pero la operación favorable no quedó verificada en la API.','http':http,'evidencia':evidencia}
                evidencia = str(carpeta/'despues.png')
                page.reload()
                page.screenshot(path=evidencia,full_page=True)
                return {'estado':'PASS','detalle':'Operación sintética ejecutada por interfaz y verificada en API; no acredita evaluación real.','http':http,'evidencia':evidencia}
            except Exception as exc:
                if page is not None:
                    try:
                        evidencia = str(carpeta/'error.png')
                        page.screenshot(path=evidencia,full_page=True)
                    except Exception:
                        evidencia = ''
                return {'estado':'BLOCKED','detalle':str(exc) if isinstance(exc,Bloqueo) else f'No se completó la etapa ({type(exc).__name__}); revisar estado antes de repetir.', 'http':http,'evidencia':evidencia}
            finally:
                browser.close()
    except Exception as exc:
        return {'estado':'BLOCKED','detalle':f'No se pudo iniciar Chromium ({type(exc).__name__}).','http':http}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--programa',required=True,choices=PROGRAMAS)
    parser.add_argument('--etapa',required=True,choices=ETAPAS)
    parser.add_argument('--id',required=True,type=int)
    parser.add_argument('--convocatoria-id',required=True,type=int)
    parser.add_argument('--evidencia',required=True,type=Path)
    parser.add_argument('--autorizado',action='store_true',help='Confirma operaciones sintéticas locales para el expediente indicado.')
    a = parser.parse_args()
    print(json.dumps(ejecutar(a.programa,a.etapa,a.id,a.convocatoria_id,a.evidencia,a.autorizado),ensure_ascii=False))


if __name__=='__main__':
    main()
