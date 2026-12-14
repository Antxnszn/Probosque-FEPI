"""Captura visual de seguimiento de expedientes ficticios de los cinco programas."""
import argparse
import json
import logging
import os
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from playwright.sync_api import Page, sync_playwright
from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.areas.delegacion import DelegacionAutomation
from cc_automation.comun.flujo import pdf_ficticio
from cc_automation.comun.modelos import BASE, ROOT
from cc_automation.comun.registro_solicitante import api_get

LOG = logging.getLogger(__name__)

class SeguimientoAutomation:
    """Prepara documentos de verificación y opciones disponibles para revisión."""
    def __init__(self) -> None:
        self.programa = 'CC'
        self.convocatoria = None
        self.evidencia = DelegacionAutomation()
        self.evidencia.carpeta = ROOT / 'evidencias' / self.programa / 'seguimiento' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.control = {'solicitud_id': None, 'compromisos': set(), 'ruta': None, 'restantes': 0, 'terminar': False}

    def seguridad(self, page: Page) -> None:
        def ruta(route):
            request = route.request
            url = urlparse(request.url)
            if url.hostname not in ('localhost','127.0.0.1','::1') or (url.scheme,url.netloc) != (urlparse(BASE).scheme,urlparse(BASE).netloc):
                return route.abort()
            if request.method not in ('GET','HEAD','OPTIONS'):
                sesion = request.method == 'POST' and url.path == '/api/tramite/v1/sesion'
                autorizado = request.method == 'POST' and self.control['restantes'] > 0 and url.path == self.control['ruta']
                if autorizado:
                    self.control['restantes'] -= 1
                    if self.control['restantes'] == 0: self.control['ruta'] = None
                if not (sesion or autorizado):
                    return route.fulfill(status=403,content_type='application/json',body=json.dumps({'detail':'Confirma la operación de seguimiento en el navegador.'}))
            return route.continue_()
        page.route('**/*', ruta)
        page.on('response', lambda r:self.evidencia.resultado['errores_http'].append({'estado':r.status,'url':r.url.split('?')[0]}) if r.status >= 400 else None)

    def login(self, page: Page, correo: str) -> None:
        page.goto(BASE+'/tramite')
        page.get_by_role('heading',name='Soy personal',exact=True).click()
        page.locator('input[name=correo]').fill(correo)
        page.locator('input[name=password]').fill(CredencialesLocales.password())
        with page.expect_response(lambda r:r.request.method == 'POST' and urlparse(r.url).path == '/api/tramite/v1/sesion') as respuesta:
            page.get_by_role('button',name='Entrar',exact=True).click()
        r=respuesta.value
        if not r.ok or r.json().get('puesto') != 'seguimiento':
            raise RuntimeError(f'No se inició sesión con Seguimiento: HTTP {r.status}.')
        page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")

    def seleccionar(self, page: Page, identificador: int | None) -> dict:
        from cc_automation.comun.area_final import seleccionar_expediente
        from cc_automation.orquestador import FlujoIntegral
        contexto = FlujoIntegral(); contexto.programa = self.programa
        bd = seleccionar_expediente(contexto.filas(), self.programa, identificador, self.convocatoria)
        if bd.get("estado") not in ("formalizada", "seguimiento", "cerrada", "archivada"):
            raise RuntimeError(f"Expediente {identificador}: estado {bd.get('estado')}. Seguimiento requiere contrato formalizado; la carga de adhesión no lo sustituye.")
        filas = api_get(page, "/seguimiento/solicitudes")
        fila = seleccionar_expediente(filas, self.programa, identificador, bd["convocatoria_id"])
        if not (fila.get('contrato') or {}).get('formalizado'):
            raise RuntimeError('El expediente no tiene contrato formalizado. Cargar adhesión no equivale a formalizar.')
        return fila

    def revisar(self, page: Page) -> None:
        def accion(source, valor, extra):
            if valor == 'terminar':
                self.control['terminar']=True
                return True
            ident=self.control['solicitud_id']
            if valor == 'compromiso':
                try: compromiso=int(extra)
                except (TypeError,ValueError): return False
                if compromiso not in self.control['compromisos']: return False
                ruta=f'/api/tramite/v1/seguimiento/compromisos/{compromiso}'
                cantidad=1
            elif valor in ('verificacion','informe','cierre'):
                ruta=f'/api/tramite/v1/seguimiento/solicitudes/{ident}/{valor}'
                cantidad=min(max(int(extra or 1),1),20) if valor == 'verificacion' else 1
            else: return False
            self.control['ruta']=ruta
            self.control['restantes']=cantidad
            return True
        page.expose_binding('cc_seguimiento_accion',accion)
        page.evaluate(r'''() => {
          let reentrada=false;
          function confirmar(titulo, continuar) {
            const fondo=document.createElement('div'); fondo.style.cssText='position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:2147483647;display:grid;place-items:center';
            const caja=document.createElement('div'); caja.style.cssText='background:white;color:#173b2c;padding:24px;border-radius:8px;max-width:480px;font:16px sans-serif';
            const h=document.createElement('h2'); h.textContent=titulo;
            const p=document.createElement('p'); p.textContent='Se modificará el expediente ficticio local. Los datos de prueba no acreditan avances reales. ¿Autorizas continuar?';
            const no=document.createElement('button'); no.type='button'; no.textContent='Cancelar';
            const si=document.createElement('button'); si.type='button'; si.textContent='Confirmar';
            no.style.cssText=si.style.cssText='margin:10px;padding:10px'; no.onclick=()=>fondo.remove();
            si.onclick=async()=>{fondo.remove();await continuar();}; caja.append(h,p,no,si);fondo.append(caja);document.body.append(fondo);
          }
          document.addEventListener('click',e=>{
            const boton=e.target.closest('button');
            const compromiso=e.target.closest('input[type=checkbox][data-cc-compromiso]');
            if(reentrada || (!boton && !compromiso)) return;
            let tipo='', extra=1, target=boton;
            if(compromiso){tipo='compromiso';extra=compromiso.dataset.ccCompromiso;target=compromiso;}
            else {
              const acciones={'Guardar verificación':'verificacion','Guardar marca':'informe','Guardar resultado':'cierre'};
              tipo=acciones[boton.textContent.trim()] || '';
              if(tipo==='verificacion') extra=[...boton.closest('form').querySelectorAll('input[type=file]')].filter(i=>i.files.length).length;
            }
            if(!tipo) return;
            e.preventDefault();e.stopImmediatePropagation();
            confirmar(tipo === 'compromiso' ? 'Actualizar compromiso de prueba' : boton.textContent.trim(),async()=>{
              if(await window.cc_seguimiento_accion(tipo,extra)){reentrada=true;target.click();reentrada=false;}
            });
          },true);
          const terminar=document.createElement('button');terminar.type='button';terminar.textContent='Terminar revisión';
          terminar.style.cssText='position:fixed;right:20px;bottom:20px;z-index:2147483646;padding:12px;background:#214f3d;color:white;border:0;border-radius:6px;cursor:pointer';
          terminar.onclick=()=>window.cc_seguimiento_accion('terminar',0);document.body.append(terminar);
        }''')
        print('Revisa Seguimiento en Chromium. Cada cambio requiere confirmación; también puedes terminar sin guardar.',flush=True)
        while not self.control['terminar'] and not page.is_closed():
            try: page.wait_for_timeout(250)
            except Exception:
                if not page.is_closed(): raise
        self.control['ruta']=None
        self.control['restantes']=0

    def ejecutar(self, page: Page, identificador: int | None) -> None:
        seleccionada=self.seleccionar(page,identificador)
        ident=seleccionada['id']
        fila=api_get(page,f'/seguimiento/solicitudes/{ident}')
        from cc_automation.comun.area_final import identidad
        identidad(fila, self.programa, ident, seleccionada.get('convocatoria_id'))
        if not (fila.get('contrato') or {}).get('formalizado'):
            raise RuntimeError('El contrato no está formalizado.')
        if (fila.get('cierre') or {}).get('tipo'):
            self.verificar_cierre(fila, ident, seleccionada.get('convocatoria_id'))
            return
        self.control['solicitud_id']=ident
        compromisos=(fila.get('contrato') or {}).get('compromisos') or []
        self.control['compromisos']={c['id'] for c in compromisos}
        self.evidencia.resultado.update({'programa':self.programa,'solicitud_id':ident,'convocatoria_id':fila.get('convocatoria_id'),'estado_inicial':fila.get('estado')})
        token=page.evaluate("localStorage.getItem('fepi_tramite_token')")
        page.goto(f'{BASE}/tramite/seguimiento/{ident}')
        page.get_by_role('heading',name='Compromisos',exact=True).wait_for(timeout=15000)
        seccion=page.locator('section.bloque').filter(has=page.get_by_role('heading',name='Compromisos',exact=True))
        cajas=seccion.locator('input[type=checkbox]')
        if cajas.count() != len(compromisos): raise RuntimeError('La lista de compromisos no coincide con el expediente.')
        for index, compromiso in enumerate(compromisos):
            cajas.nth(index).evaluate('(e,id)=>e.setAttribute("data-cc-compromiso",String(id))',compromiso['id'])
        piezas=fila.get('verificacion') or []
        archivos={}
        verificacion=page.locator('section.bloque').filter(has=page.get_by_role('heading',name='Verificación',exact=True))
        for pieza in piezas:
            if pieza.get('documento_id'): continue
            clave=pieza['clave']
            if not clave.isidentifier(): raise ValueError('Clave documental inesperada.')
            archivo=self.evidencia.carpeta/f'VERIFICACION_{clave.upper()}_FICTICIA.pdf'
            pdf_ficticio(archivo)
            verificacion.locator(f'input[type=file][name="{clave}"]').set_input_files(str(archivo))
            archivos[clave]=str(archivo)
        self.evidencia.resultado.update({'archivos_ficticios':archivos,'compromisos_disponibles':len(compromisos),'informe_inicial':fila.get('informe'),'cierre_inicial':fila.get('cierre')})
        informe=fila.get('informe') or {}
        piezas_informe=informe.get('archivos') or []
        completo=bool(piezas_informe) and all(p.get('documento_id') for p in piezas_informe)
        if completo and not informe.get('marca'):
            page.get_by_role('radio',name='Aprobado',exact=True).check()
            self.evidencia.registrar('Informe final','NOT_VERIFIED','Opción de prueba seleccionada; no se ha guardado.')
        elif not completo:
            self.evidencia.registrar('Informe final','NOT_VERIFIED','Faltan piezas del informe final. Ejecuta informe_beneficiario con la cuenta propietaria.')
        if informe.get('marca') == 'aprobado' and not (fila.get('cierre') or {}).get('tipo'):
            page.get_by_role('radio',name='Cierre',exact=True).check()
            self.evidencia.registrar('Resultado de apoyo','NOT_VERIFIED','Cierre seleccionado en pantalla; no se ha registrado.')
        else:
            self.evidencia.registrar('Resultado de apoyo','NOT_VERIFIED','Aprueba el informe y luego selecciona el cierre en esta ventana.')
        self.evidencia.captura(page,'seguimiento')
        self.evidencia.registrar('Verificación','NOT_VERIFIED',f'{len(archivos)} archivos ficticios seleccionados; compromisos preservados hasta autorización.')
        self.revisar(page)
        try:
            req=Request(f'{BASE}/api/tramite/v1/seguimiento/solicitudes/{ident}',headers={'Authorization':f'Bearer {token}','Accept':'application/json'})
            with urlopen(req,timeout=15) as response: actual=json.load(response)
            self.verificar_cierre(actual, ident, seleccionada.get('convocatoria_id'))
        except Exception as exc:
            self.evidencia.registrar('Verificación final','BLOCKED',str(exc))

    def verificar_cierre(self, actual, ident, convocatoria):
        from cc_automation.comun.area_final import identidad
        identidad(actual, self.programa, ident, convocatoria)
        cierre = actual.get('cierre') or {}
        piezas = {p.get('clave') for p in cierre.get('archivos', []) if p.get('documento_id')}
        ok = (actual.get('estado') == 'cerrada' and bool(cierre.get('tipo')) and
              (actual.get('informe') or {}).get('marca') == 'aprobado' and piezas == {'pagos','predio','administrativo'})
        self.evidencia.resultado.update({'programa':self.programa,'solicitud_id':ident,'estado_final':actual.get('estado'),'verificacion_final':actual.get('verificacion'),'informe_final':actual.get('informe'),'cierre_final':cierre,'persistencia_verificada':ok})
        self.evidencia.registrar('Resultado de apoyo','PASS' if ok else 'BLOCKED', 'Cierre y tres documentos persistidos.' if ok else 'Cierre no confirmado. Verifica informe final, compromisos y resultado.')

    def run(self) -> None:
        logging.basicConfig(level=logging.INFO,format='%(levelname)s: %(message)s')
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--correo',default='seguimiento@example.test')
        parser.add_argument('--id',type=int,required=True,help='ID del expediente ficticio')
        parser.add_argument('--programa',type=str.upper,choices=('CC','PSA','RHF','PS','MFS'),default='CC')
        parser.add_argument('--convocatoria-id',type=int)
        args=parser.parse_args()
        if not args.correo.lower().endswith('@example.test'): raise SystemExit('Solo se permiten cuentas ficticias @example.test.')
        if args.id <= 0 or (args.convocatoria_id is not None and args.convocatoria_id <= 0): parser.error('Identificadores positivos requeridos.')
        self.programa = args.programa
        self.convocatoria = args.convocatoria_id
        self.evidencia.carpeta = ROOT / 'evidencias' / self.programa / 'seguimiento' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.evidencia.resultado.update({'programa':self.programa,'solicitud_id':args.id})
        self.evidencia.carpeta.mkdir(parents=True)
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=False)
                try:
                    page=browser.new_page(viewport={'width':1440,'height':1100},service_workers='block')
                    page.set_default_timeout(5000)
                    self.seguridad(page)
                    self.login(page,args.correo)
                    self.ejecutar(page,args.id)
                except Exception:
                    try: self.evidencia.captura(page,'error')
                    except Exception: pass
                    raise
                finally: browser.close()
        except Exception as exc:
            LOG.error('Ejecución bloqueada: %s',exc)
            self.evidencia.registrar('Ejecución','BLOCKED',str(exc))
        finally:
            datos=json.dumps(self.evidencia.resultado,ensure_ascii=False,indent=2)
            (self.evidencia.carpeta/'resultado.json').write_text(datos,encoding='utf-8')
            destino = os.environ.get(f'{self.programa}_FLUJO_SEGUIMIENTO_RESULTADO') or os.environ.get('CC_FLUJO_SEGUIMIENTO_RESULTADO')
            if destino:
                Path(destino).parent.mkdir(parents=True, exist_ok=True)
                Path(destino).write_text(datos,encoding='utf-8')
            print(f'Evidencia: {self.evidencia.carpeta}')
        if any(x['estado'] in ('FAIL','BLOCKED') for x in self.evidencia.resultado['resultados']): raise SystemExit(1)

