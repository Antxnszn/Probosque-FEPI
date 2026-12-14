"""Verificación visual de expedientes ficticios de cierre por programa."""
import argparse
import hashlib
import io
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import Page, sync_playwright
from pypdf import PdfReader
from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.areas.delegacion import DelegacionAutomation
from cc_automation.comun.modelos import BASE, ROOT
from cc_automation.comun.registro_solicitante import api_get
from cc_automation.comun.cuentas_programa import PROGRAMAS

LOG = logging.getLogger(__name__)
PIEZAS = {'pagos':'Expediente de pagos','predio':'Expediente del predio','administrativo':'Expediente administrativo'}

class GestionDocumentalAutomation:
    """Consulta archivos reales del sistema local sin generar cierres."""
    def __init__(self, programa: str = 'CC') -> None:
        if programa not in PROGRAMAS:
            raise ValueError('Programa no admitido.')
        self.programa = programa
        self.evidencia = DelegacionAutomation()
        self.evidencia.carpeta = ROOT / 'evidencias' / programa / 'gestion_documental' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')

    def seguridad(self, page: Page) -> None:
        def ruta(route):
            req = route.request
            url = urlparse(req.url)
            if url.scheme not in ('http', 'https') or url.hostname not in ('localhost', '127.0.0.1', '::1'):
                return route.abort()
            if req.method not in ('GET', 'HEAD', 'OPTIONS') and not (req.method == 'POST' and url.path == '/api/tramite/v1/sesion'):
                return route.fulfill(status=403, content_type='application/json', body=json.dumps({'detail':'Esta prueba solo consulta documentos.'}))
            return route.continue_()
        page.route('**/*', ruta)
        page.on('response', lambda r: self.evidencia.resultado['errores_http'].append({'estado':r.status, 'url':r.url.split('?')[0]}) if r.status >= 400 else None)

    def login(self, page: Page, correo: str) -> None:
        page.goto(BASE + '/tramite')
        page.get_by_role('heading', name='Soy personal', exact=True).click()
        page.locator('input[name=correo]').fill(correo)
        page.locator('input[name=password]').fill(CredencialesLocales.password())
        with page.expect_response(lambda r: r.request.method == 'POST' and urlparse(r.url).path == '/api/tramite/v1/sesion') as respuesta:
            page.get_by_role('button',name='Entrar',exact=True).click()
        if not respuesta.value.ok or respuesta.value.json().get('puesto') != 'gestion_documental':
            raise RuntimeError(f'No se inició sesión con Gestión Documental: HTTP {respuesta.value.status}.')
        page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")

    def seleccionar(self, page: Page, identificador: int | None) -> dict:
        filas = api_get(page, '/archivo/solicitudes')
        if not isinstance(filas, list): raise RuntimeError('La bandeja no devolvió una lista de expedientes.')
        claves = ('ficticio','ficticia',f'{self.programa.lower()}-test','demo-predio','predio de prueba')
        filas = [f for f in filas if f.get('programa') == self.programa and any(k in str(f.get('nombre_predio','')).casefold() for k in claves)]
        if identificador is not None: filas = [f for f in filas if f.get('id') == identificador]
        if not filas:
            raise RuntimeError(f'No hay expediente {self.programa} ficticio cerrado disponible en Gestión Documental.')
        return sorted(filas, key=lambda f:f['id'])[0]

    def ejecutar(self, page: Page, identificador: int | None) -> None:
        fila = self.seleccionar(page, identificador)
        ident = fila['id']
        piezas = {p.get('clave'):p for p in (fila.get('cierre') or {}).get('archivos', [])}
        self.evidencia.resultado.update({'programa': self.programa, 'solicitud_id':ident,'estado_final':fila.get('estado') or 'NOT_VERIFIED','cierre':(fila.get('cierre') or {}).get('tipo'),'archivos':[]})
        page.goto(BASE + '/tramite/archivo')
        page.get_by_role('heading',name='Expedientes del cierre',exact=True).wait_for()
        folio = str(fila.get('folio') or '')
        if not folio: raise RuntimeError('El expediente no muestra folio para identificar su sección.')
        tarjeta = page.locator('section.bloque').filter(has_text=folio)
        if tarjeta.count() != 1: raise RuntimeError('No se pudo identificar una sección única por folio.')
        self.evidencia.captura(page, 'bandeja_documental')
        for clave, titulo in PIEZAS.items():
            pieza = piezas.get(clave) or {}
            archivo_id = pieza.get('documento_id')
            if not archivo_id:
                self.evidencia.registrar(titulo,'BLOCKED','El cierre no registra este archivo.')
                continue
            fila_archivo = tarjeta.locator('.compromiso').filter(has_text=titulo)
            if fila_archivo.count() != 1:
                self.evidencia.registrar(titulo,'FAIL','No se encontró el control correspondiente en la interfaz.')
                continue
            boton = fila_archivo.get_by_role('button',name='Descargar',exact=True)
            ruta = f'/api/tramite/v1/solicitudes/{ident}/archivos/{archivo_id}'
            try:
                with page.expect_popup(timeout=15000) as ventana:
                    with page.expect_response(lambda r: r.request.method == 'GET' and urlparse(r.url).path == ruta, timeout=15000) as respuesta:
                        boton.click()
                popup = ventana.value
                try:
                    response = respuesta.value
                    if not response.ok: raise RuntimeError(f'HTTP {response.status}')
                    contenido = response.body()
                    if not contenido.startswith(b'%PDF-'): raise ValueError('La respuesta no es un PDF.')
                    lector = PdfReader(io.BytesIO(contenido))
                    if not lector.pages: raise ValueError('El PDF no contiene páginas.')
                    destino = self.evidencia.carpeta / f'{clave}.pdf'
                    destino.write_bytes(contenido)
                    self.evidencia.resultado['archivos'].append({'clave':clave,'documento_id':archivo_id,'paginas':len(lector.pages),'sha256':hashlib.sha256(contenido).hexdigest(),'ruta':str(destino)})
                    self.evidencia.registrar(titulo,'PASS',f'PDF abierto desde la interfaz; {len(lector.pages)} página(s).')
                finally:
                    popup.close()
            except Exception as exc:
                self.evidencia.registrar(titulo,'FAIL',str(exc))
        page.bring_to_front()
        print('Revisa los resultados en Chromium. Esta prueba no modifica el expediente.',flush=True)
        input('Presiona Enter en esta terminal cuando termines: ')

    def run(self) -> None:
        logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--correo',default='gestion_documental@example.test')
        parser.add_argument('--id',type=int,help='ID del expediente ficticio cerrado')
        parser.add_argument('--programa', type=str.upper, choices=PROGRAMAS, default='CC')
        args = parser.parse_args()
        self.programa = args.programa
        self.evidencia.carpeta = ROOT / 'evidencias' / self.programa / 'gestion_documental' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        if not args.correo.lower().endswith('@example.test'): raise SystemExit('Solo se permiten cuentas ficticias @example.test.')
        self.evidencia.carpeta.mkdir(parents=True)
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=False)
                try:
                    page = browser.new_page(viewport={'width':1440,'height':1100})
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
            datos = json.dumps(self.evidencia.resultado,ensure_ascii=False,indent=2)
            (self.evidencia.carpeta/'resultado.json').write_text(datos,encoding='utf-8')
            destino = os.environ.get(f'{self.programa}_FLUJO_DOCUMENTAL_RESULTADO') or os.environ.get('CC_FLUJO_DOCUMENTAL_RESULTADO')
            if destino:
                Path(destino).write_text(datos,encoding='utf-8')
            print(f'Evidencia: {self.evidencia.carpeta}')
        if any(x['estado'] in ('FAIL','BLOCKED') for x in self.evidencia.resultado['resultados']): raise SystemExit(1)
