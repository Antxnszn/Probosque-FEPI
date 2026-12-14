"""Captura visual de contratos CC ficticios en la instancia local."""
import argparse
import json
import logging
import os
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

class ContratoAutomation:
    """Prepara un contrato sintético, sujeto a revisión y decisión humana."""
    def __init__(self) -> None:
        self.evidencia = DelegacionAutomation()
        self.evidencia.carpeta = ROOT / 'evidencias' / 'CC' / 'contratos' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.control = {'solicitud_id': None, 'autorizar': False, 'terminar': False}

    def seguridad(self, page: Page) -> None:
        def ruta(route):
            req = route.request
            url = urlparse(req.url)
            if url.scheme not in ('http','https') or url.hostname not in ('localhost','127.0.0.1','::1'):
                return route.abort()
            if req.method not in ('GET','HEAD','OPTIONS'):
                sesion = req.method == 'POST' and url.path == '/api/tramite/v1/sesion'
                contrato = (req.method == 'POST' and self.control['autorizar'] and url.path ==
                            f"/api/tramite/v1/finanzas/solicitudes/{self.control['solicitud_id']}/contrato")
                if contrato: self.control['autorizar'] = False
                if not (sesion or contrato):
                    return route.fulfill(status=403,content_type='application/json',body=json.dumps({'detail':'Confirma el guardado en el navegador.'}))
            return route.continue_()
        page.route('**/*',ruta)
        page.on('response',lambda r:self.evidencia.resultado['errores_http'].append({'estado':r.status,'url':r.url.split('?')[0]}) if r.status >= 400 else None)

    def login(self,page: Page,correo: str) -> None:
        page.goto(BASE+'/tramite')
        page.get_by_role('heading',name='Soy personal',exact=True).click()
        page.locator('input[name=correo]').fill(correo)
        page.locator('input[name=password]').fill(CredencialesLocales.password())
        with page.expect_response(lambda r:r.request.method == 'POST' and urlparse(r.url).path == '/api/tramite/v1/sesion') as respuesta:
            page.get_by_role('button',name='Entrar',exact=True).click()
        r=respuesta.value
        if not r.ok or r.json().get('puesto') != 'administracion_finanzas':
            raise RuntimeError(f'No se inició sesión con Administración y Finanzas: HTTP {r.status}.')
        page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")

    def seleccionar(self,page: Page,identificador: int | None) -> dict:
        filas=api_get(page,'/finanzas/solicitudes')
        claves=('ficticio','ficticia','cc-test','demo-predio','predio de prueba')
        filas=[f for f in filas if f.get('programa') == 'CC' and any(k in str(f.get('nombre_predio','')).casefold() for k in claves)]
        if identificador is not None: filas=[f for f in filas if f.get('id') == identificador]
        candidatos=[f for f in filas if (f.get('resolucion') or {}).get('resultado') == 'aprobada' and not f.get('contrato')]
        if not candidatos:
            self.evidencia.resultado['expedientes_ficticios']=[{'id':f.get('id'),'estado':f.get('estado'),'resolucion':(f.get('resolucion') or {}).get('resultado'),'contrato_existente':bool(f.get('contrato'))} for f in filas]
            raise RuntimeError('No hay expediente CC ficticio aprobado y sin contrato; no se modifican contratos existentes.')
        return sorted(candidatos,key=lambda f:f['id'])[0]

    def revisar(self,page: Page) -> None:
        def accion(source,valor):
            if valor == 'guardar': self.control['autorizar']=True
            elif valor == 'terminar': self.control['terminar']=True
            return True
        page.expose_binding('cc_contrato_accion',accion)
        page.evaluate(r'''() => {
          let reentrada=false;
          document.addEventListener('click',e => {
            const boton=e.target.closest('button');
            if (!boton || reentrada || boton.textContent.trim() !== 'Guardar contrato') return;
            e.preventDefault(); e.stopImmediatePropagation();
            const fondo=document.createElement('div');
            fondo.style.cssText='position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:2147483647;display:grid;place-items:center';
            const caja=document.createElement('div');
            caja.style.cssText='background:white;color:#173b2c;padding:24px;border-radius:8px;max-width:480px;font:16px sans-serif';
            const titulo=document.createElement('h2'); titulo.textContent='Guardar contrato de prueba';
            const texto=document.createElement('p'); texto.textContent='Los documentos y la CLABE son ficticios y no demuestran una firma. ¿Autorizas guardar el contrato de prueba?';
            const cancelar=document.createElement('button'); cancelar.type='button'; cancelar.textContent='Cancelar';
            const aceptar=document.createElement('button'); aceptar.type='button'; aceptar.textContent='Confirmar';
            cancelar.style.cssText=aceptar.style.cssText='margin:10px;padding:10px';
            cancelar.onclick=()=>fondo.remove();
            aceptar.onclick=async()=>{fondo.remove();await window.cc_contrato_accion('guardar');reentrada=true;boton.click();reentrada=false;};
            caja.append(titulo,texto,cancelar,aceptar); fondo.append(caja); document.body.append(fondo);
          },true);
          const terminar=document.createElement('button'); terminar.type='button'; terminar.textContent='Terminar revisión';
          terminar.style.cssText='position:fixed;right:20px;bottom:20px;z-index:2147483646;padding:12px;background:#214f3d;color:white;border:0;border-radius:6px;cursor:pointer';
          terminar.onclick=()=>window.cc_contrato_accion('terminar'); document.body.append(terminar);
        }''')
        print('Revisa el contrato y los archivos ficticios en Chromium. Puedes guardar tras confirmar o terminar sin guardar.',flush=True)
        while not self.control['terminar'] and not page.is_closed():
            try: page.wait_for_timeout(250)
            except Exception:
                if not page.is_closed(): raise
        self.control['autorizar']=False

    def ejecutar(self,page: Page,identificador: int | None) -> None:
        seleccionada=self.seleccionar(page,identificador)
        ident=seleccionada['id']
        fila=api_get(page,f'/finanzas/solicitudes/{ident}')
        if fila.get('contrato') or (fila.get('resolucion') or {}).get('resultado') != 'aprobada':
            raise RuntimeError('El expediente cambió de estado o ya tiene un contrato; operación cancelada.')
        self.control['solicitud_id']=ident
        self.evidencia.resultado.update({'solicitud_id':ident,'estado_inicial':fila.get('estado')})
        token=page.evaluate("localStorage.getItem('fepi_tramite_token')")
        page.goto(f'{BASE}/tramite/finanzas/{ident}')
        formulario=page.locator('section.bloque form')
        formulario.wait_for(timeout=15000)
        archivos={}
        contrato=self.evidencia.carpeta/'CONTRATO_FICTICIO_SIN_FIRMA.pdf'
        pdf_ficticio(contrato)
        formulario.locator('input[type=file][name=archivo]').set_input_files(str(contrato))
        archivos['contrato']=str(contrato)
        if fila.get('pide_clabe'):
            formulario.locator('input[name=clabe]').fill('000000000000000000')
        for pieza in fila.get('anexos') or []:
            clave=pieza['clave']
            pdf=self.evidencia.carpeta/f'ANEXO_{clave.upper()}_FICTICIO_SIN_VALIDEZ.pdf'
            pdf_ficticio(pdf)
            formulario.locator(f'input[type=file][name="{clave}"]').set_input_files(str(pdf))
            archivos[clave]=str(pdf)
        formulario.get_by_label('Renglón 1',exact=True).fill('PRUEBA DE SOFTWARE: compromiso ficticio de conservación, sin obligación real.')
        formulario.locator('select').select_option('no')
        self.evidencia.resultado.update({'archivos_ficticios':archivos,'clabe_ficticia':bool(fila.get('pide_clabe')),'formalizacion_capturada':'no'})
        self.evidencia.resultado['campos']=formulario.locator('input,select,textarea').evaluate_all('es=>es.map(e=>({nombre:e.name,etiqueta:e.closest("label")?.innerText || e.name,tipo:e.type,valor:e.type === "file" ? Array.from(e.files).map(f=>f.name) : e.name === "clabe" ? "CLABE ficticia de prueba" : e.value}))')
        self.evidencia.captura(page,'contrato')
        self.evidencia.registrar('Formulario de contrato','PASS','PDF sin firma, anexos y compromiso ficticios seleccionados; estado sin formalizar.')
        self.revisar(page)
        try:
            req=Request(f'{BASE}/api/tramite/v1/finanzas/solicitudes/{ident}',headers={'Authorization':f'Bearer {token}','Accept':'application/json'})
            with urlopen(req,timeout=15) as response: actual=json.load(response)
            guardado=actual.get('contrato')
            self.evidencia.resultado.update({'estado_final':actual.get('estado'),'contrato_guardado':bool(guardado),'formalizado':bool((guardado or {}).get('formalizado'))})
            if guardado and guardado.get('documento_id'):
                self.evidencia.resultado['persistencia_verificada']=True
                self.evidencia.registrar('Contrato guardado','PASS',f"Contrato confirmado; formalizado: {bool(guardado.get('formalizado'))}.")
            else:
                self.evidencia.registrar('Contrato guardado','NOT_VERIFIED','No se guardó un contrato durante la revisión.')
        except Exception as exc:
            self.evidencia.registrar('Verificación final','NOT_VERIFIED',str(exc))

    def run(self) -> None:
        logging.basicConfig(level=logging.INFO,format='%(levelname)s: %(message)s')
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--correo',default='administracion_finanzas@example.test')
        parser.add_argument('--id',type=int,help='ID del expediente CC ficticio')
        args=parser.parse_args()
        if not args.correo.lower().endswith('@example.test'): raise SystemExit('Solo se permiten cuentas ficticias @example.test.')
        self.evidencia.carpeta.mkdir(parents=True)
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=False)
                try:
                    page=browser.new_page(viewport={'width':1440,'height':1100})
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
            if os.environ.get('CC_FLUJO_CONTRATO_RESULTADO'):
                Path(os.environ['CC_FLUJO_CONTRATO_RESULTADO']).write_text(datos,encoding='utf-8')
            print(f'Evidencia: {self.evidencia.carpeta}')
        if any(x['estado'] in ('FAIL','BLOCKED') for x in self.evidencia.resultado['resultados']): raise SystemExit(1)
