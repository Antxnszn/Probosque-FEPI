"""Consulta de persistencia y adaptadores headless de adhesión/archivo, solo local.
No modifica estados por SQL, no formaliza contratos ni publica listas.
"""
import argparse
import hashlib
import io
import json
import re
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright
from pypdf import PdfReader
from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.comun.modelos import BASE
from cc_automation.comun.flujo import pdf_ficticio
from cc_automation.comun.registro_solicitante import api_get
from cc_automation.automatico.evaluacion import identidad, verificar_cuenta, verificado, Bloqueo, PROGRAMAS

AVANZADOS = {'recibida','dictaminada_juridico','dictaminada_tecnico','resuelta','formalizada','seguimiento','cerrada','archivada'}
PIEZAS_CIERRE = {'pagos':'Expediente de pagos','predio':'Expediente del predio','administrativo':'Expediente administrativo'}
ROLES = {'consulta':'coordinacion_delegaciones','convocatoria':'convocatorias','adhesion':'area_tecnica','documental':'gestion_documental','archivo_uippe':'uippe'}


def piezas_completas(piezas):
    return bool(piezas) and all(type(p.get('documento_id')) is int and p['documento_id'] > 0 for p in piezas)


def hechos(fila):
    """Solo devuelve hechos de persistencia; no prueba que se realizó una operación ahora."""
    estado = fila.get('estado')
    contrato = fila.get('contrato') or {}
    informe = fila.get('informe') or {}
    visita = fila.get('informe_visita') or {}
    cierre = fila.get('cierre') or {}
    resolucion = fila.get('resolucion') or {}
    archivos = fila.get('archivos') or []
    adhesion = [a['id'] for a in archivos if a.get('clase') == 'contrato_adhesion' and a.get('id')]
    # No equiparar borrador del informe con informe finalizado.
    medicion = (fila.get('validacion_superficie') or {}).get('comprobada')
    poligono = bool(fila.get('poligono_visita'))
    visita_ok = bool(medicion is not None and poligono and fila.get('minuta_visita') and fila.get('diagnostico_visita'))
    formalizado = contrato.get('formalizado') is True and bool(contrato.get('documento_id')) and estado in {'formalizada','seguimiento','cerrada','archivada'}
    cierre_ok = bool(estado in {'cerrada','archivada'} and cierre.get('tipo') and piezas_completas(cierre.get('archivos') or []) and {p.get('clave') for p in cierre.get('archivos') or []} == set(PIEZAS_CIERRE))
    verificacion = fila.get('verificacion') or []
    compromisos = contrato.get('compromisos') or []
    return {
        'estado':estado, 'solicitante':bool(fila.get('prefolio') and estado != 'borrador'),
        'recepcion':bool(fila.get('folio') and estado in AVANZADOS),
        'visita':visita_ok, 'informe_visita':bool(visita.get('version') and visita.get('estado')),
        'informe_estado':visita.get('estado'), 'informe_version':visita.get('version'),
        'juridica':verificado(fila,'juridica'), 'tecnica':verificado(fila,'tecnica'), 'comite':verificado(fila,'comite'),
        'dictamen_juridico':fila.get('dictamen_juridico'), 'dictamen_tecnico':fila.get('dictamen_tecnico'),
        'resolucion':resolucion.get('resultado'), 'adhesion_ids':adhesion, 'formalizado':bool(formalizado),
        'informe_final':piezas_completas(informe.get('archivos') or []), 'marca_informe':informe.get('marca'),
        'seguimiento':bool(formalizado and compromisos and all(c.get('marcado') is True for c in compromisos) and (not verificacion or piezas_completas(verificacion)) and informe.get('marca') == 'aprobado'),
        'cierre':cierre_ok,
    }


def validar_adhesion(fila, original, programa, ident):
    if (fila.get('id') != ident or fila.get('programa') != programa or fila.get('nombre_predio') != original.get('nombre_predio') or fila.get('folio') != original.get('folio')):
        raise Bloqueo('La adhesión no coincide con el expediente verificado.')
    piezas = fila.get('piezas') or []
    claves = [p.get('clave') for p in piezas]
    if 'archivo' not in claves or len(set(claves)) != len(claves) or not set(claves) <= {'archivo','metas','asesor','documento_bancario'}:
        raise Bloqueo('Piezas de adhesión inesperadas.')
    if fila.get('adhesion') not in {'pendiente','en_expediente','falta_proyecto'}:
        raise Bloqueo('Estado de adhesión desconocido.')
    return piezas


def adhesion_ok(fila):
    return bool(fila.get('adhesion') == 'en_expediente' and piezas_completas(fila.get('piezas') or []) and (not fila.get('pide_clabe') or (fila.get('banco') and fila.get('cuenta') and re.fullmatch(r'[0-9]{18}', str(fila.get('clabe') or '')))))


def login(page, puesto):
    page.goto(BASE+'/tramite')
    page.get_by_role('heading',name='Soy personal',exact=True).click()
    page.locator('input[name=correo]').fill(puesto+'@example.test')
    page.locator('input[name=password]').fill(CredencialesLocales.password())
    with page.expect_response(lambda r:r.request.method=='POST' and urlparse(r.url).path=='/api/tramite/v1/sesion') as pending:
        page.get_by_role('button',name='Entrar',exact=True).click()
    if not pending.value.ok or pending.value.json().get('puesto') != puesto:
        raise Bloqueo(f'No se confirmó la sesión {puesto} (HTTP {pending.value.status}).')
    page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")


def original_local(programa, ident, convocatoria):
    from cc_automation.orquestador import FlujoIntegral
    r = FlujoIntegral(); r.programa = programa
    filas = r.filas()
    coincidencias = [f for f in filas if f.get('id') == ident]
    if len(coincidencias) != 1:
        raise Bloqueo('No se encontró el expediente local único.')
    fila = coincidencias[0]
    identidad(fila,programa,ident,convocatoria)
    if len([f for f in filas if str(f.get('nombre_predio') or '').strip().upper() == f'PREDIO FICTICIO {programa}-TEST-01']) != 1:
        raise Bloqueo('TEST-01 duplicado; no se permite operar.')
    return fila


def ejecutar(programa, etapa, ident, convocatoria, carpeta, autorizado=False):
    base = urlparse(BASE)
    if programa not in PROGRAMAS or etapa not in ROLES or ident <= 0 or convocatoria <= 0 or base.scheme != 'http' or base.hostname not in ('localhost','127.0.0.1','::1'):
        return {'estado':'BLOCKED','detalle':'Contexto local inválido.'}
    carpeta.mkdir(parents=True, exist_ok=True)
    http = []; evidencia = ''; armado = False; enviado = False
    operacion = f'/api/tramite/v1/tecnica/adhesion/{ident}'
    def resultado(estado, detalle, **extra):
        return {'estado':estado,'detalle':detalle,'http':http,'evidencia':evidencia,**extra}
    try:
        original = original_local(programa,ident,convocatoria)
        with sync_playwright() as p:
            browser=p.chromium.launch(headless=True)
            context=browser.new_context(viewport={'width':1440,'height':1000},service_workers='block')
            page=context.new_page(); page.set_default_timeout(10000)
            def ruta(route):
                nonlocal enviado
                req=route.request; dst=urlparse(req.url)
                if (dst.scheme,dst.netloc)!=(base.scheme,base.netloc): return route.abort()
                if req.method in ('GET','HEAD','OPTIONS'): return route.continue_()
                if req.method=='POST' and dst.path=='/api/tramite/v1/sesion': return route.continue_()
                if etapa=='adhesion' and autorizado and armado and not enviado and req.method=='POST' and dst.path==operacion:
                    enviado=True; return route.continue_()
                return route.abort()
            context.route('**/*',ruta)
            page.on('response',lambda r: http.append({'status':r.status,'path':urlparse(r.url).path}) if r.status>=400 or (r.request.method=='POST' and urlparse(r.url).path==operacion) else None)
            try:
                # Use a permitted read-only role to verify ownership even when the stage role no longer sees the expediente.
                login(page,'coordinacion_delegaciones')
                fila=api_get(page,f'/solicitudes/{ident}')
                identidad(fila,programa,ident,convocatoria); verificar_cuenta(fila,programa)
                if etapa=='consulta':
                    datos=hechos(fila)
                    evidencia=str(carpeta/'persistencia.json')
                    Path(evidencia).write_text(json.dumps({'programa':programa,'id':ident,'convocatoria_id':convocatoria,'hechos':datos},ensure_ascii=False,indent=2),encoding='utf-8')
                    return resultado('PASS','Persistencia consultada por Coordinación; sin escrituras.',hechos=datos)
                # New isolated context/session: never keep a token from another role.
                context.close()
                context=browser.new_context(viewport={'width':1440,'height':1000},service_workers='block')
                context.route('**/*',ruta); page=context.new_page(); page.set_default_timeout(10000)
                page.on('response',lambda r: http.append({'status':r.status,'path':urlparse(r.url).path}) if r.status>=400 or (r.request.method=='POST' and urlparse(r.url).path==operacion) else None)
                login(page,ROLES[etapa])
                if etapa=='convocatoria':
                    detalle=api_get(page,f'/convocatorias/{convocatoria}')
                    claves=[x.get('clave') if isinstance(x,dict) else x for x in detalle.get('programas') or []]
                    if detalle.get('id')!=convocatoria or claves != [programa] or detalle.get('estado')!='publicada' or not detalle.get('tiene_pdf') or not detalle.get('tiene_reglas'):
                        raise Bloqueo('La convocatoria vinculada no está publicada, no es exclusiva o no registra ambos documentos.')
                    evidencia=str(carpeta/'convocatoria.json'); Path(evidencia).write_text(json.dumps({'id':convocatoria,'programa':programa,'estado':detalle['estado'],'lectura':detalle.get('lectura'),'tiene_pdf':True,'tiene_reglas':True},ensure_ascii=False,indent=2),encoding='utf-8')
                    return resultado('REUSED','Convocatoria publicada vinculada y documentos registrados; no se creó otra ni se comprobó su contenido.')
                if etapa=='adhesion':
                    if (fila.get('resolucion') or {}).get('resultado')!='aprobada' or fila.get('estado') not in {'resuelta','formalizada'}:
                        raise Bloqueo('Adhesión requiere resolución aprobada y estado elegible.')
                    if hechos(fila)['formalizado'] and not hechos(fila)['adhesion_ids']:
                        return resultado('NOT_TESTED','Contrato histórico formalizado; no se cargará una adhesión adicional.')
                    detalle=f'/tecnica/adhesion/{ident}'; actual=api_get(page,detalle)
                    piezas=validar_adhesion(actual,original,programa,ident)
                    if adhesion_ok(actual):
                        evidencia=str(carpeta/'adhesion.json'); Path(evidencia).write_text(json.dumps({'id':ident,'piezas':[{'clave':x['clave'],'documento_id':x['documento_id']} for x in piezas]},ensure_ascii=False,indent=2),encoding='utf-8')
                        return resultado('REUSED','Adhesión y piezas existentes verificadas en API; no implica formalización.')
                    if actual['adhesion']!='pendiente': raise Bloqueo('Adhesión incompleta o proyecto ajustado pendiente; no se sobrescribirá.')
                    if not autorizado: return resultado('NOT_TESTED','Carga de adhesión no autorizada.')
                    page.goto(f'{BASE}/tramite/adhesion/{ident}')
                    form=page.locator('section.bloque form'); form.wait_for()
                    for pieza in piezas:
                        if pieza.get('documento_id'): continue
                        pdf=carpeta/f"ADHESION_{pieza['clave'].upper()}_FICTICIA_SIN_VALIDEZ.pdf"; pdf_ficticio(pdf)
                        form.locator(f'input[type=file][name="{pieza["clave"]}"]').set_input_files(str(pdf))
                    if programa=='PSA': form.locator('select[name=instrumento]').select_option('adhesion')
                    if actual.get('pide_clabe'):
                        if not actual.get('banco'): form.locator('select[name=banco]').select_option('BBVA México')
                        if not actual.get('cuenta'): form.locator('input[name=cuenta]').fill('0000000000')
                        if not actual.get('clabe'): form.locator('input[name=clabe]').fill('000000000000000000')
                    vigente=api_get(page,detalle); validar_adhesion(vigente,original,programa,ident)
                    if vigente != actual: raise Bloqueo('La adhesión cambió antes de guardar; no se sobrescribirá.')
                    original_local(programa,ident,convocatoria)
                    evidencia=str(carpeta/'antes.png'); page.screenshot(path=evidencia,full_page=True)
                    armado=True
                    with page.expect_response(lambda r:r.request.method=='POST' and urlparse(r.url).path==operacion) as pending:
                        form.get_by_role('button',name='Guardar contrato',exact=True).click()
                    armado=False
                    if not pending.value.ok: raise Bloqueo(f'Adhesión rechazada HTTP {pending.value.status}; sin reintento.')
                    final=api_get(page,detalle); finales=validar_adhesion(final,original,programa,ident)
                    if not adhesion_ok(final) or {x['clave'] for x in finales}!={x['clave'] for x in piezas}:
                        return resultado('FAIL','Respuesta exitosa sin adhesión completa verificada.')
                    evidencia=str(carpeta/'despues.png'); page.screenshot(path=evidencia,full_page=True)
                    return resultado('PASS','Adhesión sintética cargada por interfaz y verificada por API; formalización independiente.')
                # Document retrieval through the existing UI and exact file routes.
                filas=api_get(page,'/archivo/solicitudes')
                matches=[x for x in filas if x.get('id')==ident and x.get('programa')==programa and x.get('folio')==original.get('folio') and x.get('nombre_predio')==original.get('nombre_predio')]
                if len(matches)!=1 or not hechos(fila)['cierre']: raise Bloqueo('No existe cierre completo verificable en la bandeja.')
                piezas={x['clave']:x for x in (matches[0].get('cierre') or {}).get('archivos') or []}
                if set(piezas)!=set(PIEZAS_CIERRE) or not piezas_completas(list(piezas.values())): raise Bloqueo('Faltan documentos del cierre.')
                page.goto(BASE+'/tramite/archivo'); page.get_by_role('heading',name='Expedientes del cierre',exact=True).wait_for()
                tarjeta=page.locator('section.bloque').filter(has_text=original['folio']); tarjeta.wait_for()
                if tarjeta.count()!=1: raise Bloqueo('La tarjeta del expediente no es única.')
                descargas=[]
                for clave,titulo in PIEZAS_CIERRE.items():
                    doc=piezas[clave]['documento_id']; path=f'/api/tramite/v1/solicitudes/{ident}/archivos/{doc}'
                    control=tarjeta.locator('.compromiso').filter(has_text=titulo)
                    if control.count()!=1: raise Bloqueo(f'Control documental no único: {clave}.')
                    with page.expect_popup(timeout=15000) as popup:
                        with page.expect_response(lambda r:r.request.method=='GET' and urlparse(r.url).path==path,timeout=15000) as pending:
                            control.get_by_role('button',name='Descargar',exact=True).click()
                    try:
                        r=pending.value
                        if not r.ok: raise Bloqueo(f'Descarga {clave}: HTTP {r.status}.')
                        contenido=r.body(); paginas=len(PdfReader(io.BytesIO(contenido)).pages)
                        if not contenido.startswith(b'%PDF-') or not paginas: raise Bloqueo('PDF inválido.')
                        (carpeta/f'{clave}.pdf').write_bytes(contenido)
                        descargas.append({'clave':clave,'documento_id':doc,'paginas':paginas,'sha256':hashlib.sha256(contenido).hexdigest()})
                    finally: popup.value.close()
                evidencia=str(carpeta/'descargas.json'); Path(evidencia).write_text(json.dumps(descargas,ensure_ascii=False,indent=2),encoding='utf-8')
                return resultado('PASS','Tres PDF descargados por interfaz, validados y registrados con SHA-256.')
            except Exception as exc:
                try: evidencia=str(carpeta/'error.png'); page.screenshot(path=evidencia,full_page=True)
                except Exception: evidencia=''
                return resultado('BLOCKED',str(exc) if isinstance(exc,Bloqueo) else f'No se completó {etapa} ({type(exc).__name__}); ver HTTP y evidencia, sin reintento.')
            finally: browser.close()
    except Exception as exc:
        return resultado('BLOCKED',str(exc) if isinstance(exc,Bloqueo) else f'No se pudo preparar {etapa} ({type(exc).__name__}).')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--programa',required=True,choices=PROGRAMAS); p.add_argument('--etapa',required=True,choices=ROLES)
    p.add_argument('--id',required=True,type=int); p.add_argument('--convocatoria-id',required=True,type=int)
    p.add_argument('--evidencia',required=True,type=Path); p.add_argument('--autorizado',action='store_true')
    a=p.parse_args(); print(json.dumps(ejecutar(a.programa,a.etapa,a.id,a.convocatoria_id,a.evidencia,a.autorizado),ensure_ascii=False))

if __name__=='__main__': main()
