"""Captura visual de una resolución de Comité para expedientes CC ficticios."""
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

class ComiteAutomation:
    """Prepara una resolución simulada sin publicar listas ni firmar actas."""
    def __init__(self) -> None:
        self.evidencia = DelegacionAutomation()
        self.evidencia.carpeta = ROOT / 'evidencias' / 'CC' / 'comite' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.control = {'solicitud_id': None, 'autorizar': False, 'terminar': False}

    def seguridad(self, page: Page) -> None:
        def ruta(route):
            req = route.request
            url = urlparse(req.url)
            if url.scheme not in ('http', 'https') or url.hostname not in ('localhost', '127.0.0.1', '::1'):
                return route.abort()
            if req.method not in ('GET', 'HEAD', 'OPTIONS'):
                sesion = req.method == 'POST' and url.path == '/api/tramite/v1/sesion'
                resolucion = (req.method == 'POST' and self.control['autorizar'] and
                              url.path == f"/api/tramite/v1/comite/solicitudes/{self.control['solicitud_id']}/resolucion")
                if resolucion: self.control['autorizar'] = False
                if not (sesion or resolucion):
                    return route.fulfill(status=403, content_type='application/json', body=json.dumps({'detail':'Confirma la resolución en el navegador.'}))
            return route.continue_()
        page.route('**/*', ruta)
        page.on('response', lambda r: self.evidencia.resultado['errores_http'].append({'estado':r.status,'url':r.url.split('?')[0]}) if r.status >= 400 else None)

    def login(self, page: Page, correo: str) -> None:
        page.goto(BASE + '/tramite')
        page.get_by_role('heading', name='Soy personal', exact=True).click()
        page.locator('input[name=correo]').fill(correo)
        page.locator('input[name=password]').fill(CredencialesLocales.password())
        with page.expect_response(lambda r: r.request.method == 'POST' and urlparse(r.url).path == '/api/tramite/v1/sesion') as respuesta:
            page.get_by_role('button', name='Entrar', exact=True).click()
        if not respuesta.value.ok or respuesta.value.json().get('puesto') != 'comite':
            raise RuntimeError(f'No se inició sesión con una cuenta de Comité: HTTP {respuesta.value.status}.')
        page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")

    def seleccionar(self, page: Page, identificador: int | None) -> dict:
        filas = api_get(page, '/comite/solicitudes')
        claves = ('ficticio','ficticia','cc-test','demo-predio','predio de prueba')
        filas = [f for f in filas if f.get('programa') == 'CC' and any(k in str(f.get('nombre_predio','')).casefold() for k in claves)]
        if identificador is not None: filas = [f for f in filas if f.get('id') == identificador]
        candidatas = [f for f in filas if not f.get('resolucion') and 'aprobada' in (f.get('resultados_permitidos') or [])]
        if not candidatas:
            self.evidencia.resultado['expedientes_ficticios'] = [{'id':f.get('id'),'estado':f.get('estado'),'juridico':f.get('dictamen_juridico'),'tecnico':f.get('dictamen_tecnico'),'resolucion':(f.get('resolucion') or {}).get('resultado'),'permitidos':f.get('resultados_permitidos')} for f in filas]
            raise RuntimeError('No hay expediente CC ficticio sin resolución y habilitado para aprobación. Revisa dictámenes y resoluciones existentes.')
        return sorted(candidatas, key=lambda f: f['id'])[0]

    def revisar(self, page: Page) -> None:
        def accion(source, valor):
            if valor == 'registrar': self.control['autorizar'] = True
            elif valor == 'terminar': self.control['terminar'] = True
            return True
        page.expose_binding('cc_comite_accion', accion)
        page.evaluate(r'''() => {
          let reentrada = false;
          document.addEventListener('click', e => {
            const boton = e.target.closest('button');
            if (!boton || reentrada || boton.textContent.trim() !== 'Registrar resolución') return;
            e.preventDefault(); e.stopImmediatePropagation();
            const fondo = document.createElement('div');
            fondo.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:2147483647;display:grid;place-items:center';
            const caja = document.createElement('div');
            caja.style.cssText = 'background:white;color:#173b2c;padding:24px;border-radius:8px;max-width:460px;font:16px sans-serif';
            const titulo = document.createElement('h2'); titulo.textContent = 'Registrar resolución de prueba';
            const texto = document.createElement('p'); texto.textContent = '¿Autorizas registrar esta resolución para el expediente ficticio?';
            const cancelar = document.createElement('button'); cancelar.type='button'; cancelar.textContent='Cancelar';
            const aceptar = document.createElement('button'); aceptar.type='button'; aceptar.textContent='Confirmar';
            cancelar.style.cssText = aceptar.style.cssText = 'margin:10px;padding:10px';
            cancelar.onclick = () => fondo.remove();
            aceptar.onclick = async () => { fondo.remove(); await window.cc_comite_accion('registrar'); reentrada=true; boton.click(); reentrada=false; };
            caja.append(titulo,texto,cancelar,aceptar); fondo.append(caja); document.body.append(fondo);
          }, true);
          const terminar = document.createElement('button'); terminar.type='button'; terminar.textContent='Terminar revisión';
          terminar.style.cssText='position:fixed;right:20px;bottom:20px;z-index:2147483646;padding:12px;background:#214f3d;color:white;border:0;border-radius:6px;cursor:pointer';
          terminar.onclick=() => window.cc_comite_accion('terminar'); document.body.append(terminar);
        }''')
        print('Revisa la resolución ficticia en Chromium. Puedes confirmarla o terminar sin guardar.', flush=True)
        while not self.control['terminar'] and not page.is_closed():
            try: page.wait_for_timeout(250)
            except Exception:
                if not page.is_closed(): raise
        self.control['autorizar'] = False

    def ejecutar(self, page: Page, identificador: int | None) -> None:
        seleccionada = self.seleccionar(page, identificador)
        ident = seleccionada['id']
        detalle = api_get(page, f'/comite/solicitudes/{ident}')
        if detalle.get('resolucion') or 'aprobada' not in (detalle.get('resultados_permitidos') or []):
            raise RuntimeError('La resolución ya existe o la aprobación dejó de estar permitida.')
        self.control['solicitud_id'] = ident
        self.evidencia.resultado.update({'solicitud_id':ident,'estado_inicial':detalle.get('estado')})
        token = page.evaluate("localStorage.getItem('fepi_tramite_token')")
        page.goto(f'{BASE}/tramite/comite/{ident}#resolucion')
        form = page.locator('#resolucion form')
        form.wait_for(timeout=15000)
        form.locator('input[name=resultado][value=aprobada]').check()
        form.locator('input[name=numero_sesion]').fill('SESION FICTICIA CC PRUEBA')
        form.locator('input[name=acuerdo]').fill(f'ACUERDO FICTICIO CC-{ident}')
        fecha = api_get(page, '/fecha-operacion')['valor']
        form.locator('input[name=fecha_resolucion]').fill(fecha)
        pdf = self.evidencia.carpeta / 'ACUERDO_FICTICIO_SIN_VALIDEZ.pdf'
        pdf_ficticio(pdf)
        form.locator('input[name=archivo]').set_input_files(str(pdf))
        form.locator('textarea[name=motivo]').fill('PRUEBA DE SOFTWARE: aprobación simulada sobre expediente ficticio. Sin fundamento ni validez oficial.')
        form.locator('textarea[name=observaciones]').fill('Datos, sesión, acuerdo y documento ficticios. No representa una sesión real.')
        self.evidencia.resultado.update({'resultado_capturado':'aprobada','fecha_capturada':fecha,'archivo_ficticio':str(pdf)})
        self.evidencia.resultado['campos'] = form.locator('input,textarea').evaluate_all('es => es.map(e => ({nombre:e.name,tipo:e.type,valor:e.type === "file" ? Array.from(e.files).map(f => f.name) : e.value,seleccionado:e.type === "radio" ? e.checked : null}))')
        self.evidencia.captura(page, 'resolucion_comite')
        self.evidencia.registrar('Formulario de resolución','PASS','Aprobación y todos los campos capturados como prueba; sin afirmar un acuerdo real.')
        self.revisar(page)
        try:
            req = Request(f'{BASE}/api/tramite/v1/comite/solicitudes/{ident}',headers={'Authorization':f'Bearer {token}','Accept':'application/json'})
            with urlopen(req,timeout=15) as respuesta: actual=json.load(respuesta)
            resolucion = actual.get('resolucion')
            self.evidencia.resultado.update({'estado_final':actual.get('estado'),'resolucion':resolucion})
            if resolucion and resolucion.get('resultado') == 'aprobada' and resolucion.get('documento_id'):
                self.evidencia.resultado['persistencia_verificada'] = True
                self.evidencia.registrar('Resolución registrada','PASS','Aprobación y evidencia confirmadas por API.')
            else:
                self.evidencia.registrar('Resolución registrada','NOT_VERIFIED','No se registró una aprobación con evidencia.')
        except Exception as exc:
            self.evidencia.registrar('Verificación final','NOT_VERIFIED',str(exc))

    def run(self) -> None:
        logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--correo',default='comite@example.test')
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
            if os.environ.get('CC_FLUJO_COMITE_RESULTADO'):
                Path(os.environ['CC_FLUJO_COMITE_RESULTADO']).write_text(datos,encoding='utf-8')
            print(f'Evidencia: {self.evidencia.carpeta}')
        if any(x['estado'] in ('FAIL','BLOCKED') for x in self.evidencia.resultado['resultados']): raise SystemExit(1)
