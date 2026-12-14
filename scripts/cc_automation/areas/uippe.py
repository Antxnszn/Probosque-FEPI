"""Consulta visual de indicadores y expedientes CC para UIPPE."""
import argparse
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import Page, sync_playwright
from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.comun.modelos import BASE, ROOT
from cc_automation.comun.registro_solicitante import api_get
from cc_automation.areas.gestion_documental import GestionDocumentalAutomation

LOG = logging.getLogger(__name__)

class UippeAutomation:
    """Contrasta la tabla visible con la API y revisa expedientes cerrados."""
    def __init__(self) -> None:
        self.documental = GestionDocumentalAutomation()
        self.evidencia = self.documental.evidencia
        self.evidencia.carpeta = ROOT / 'evidencias' / 'CC' / 'uippe' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')

    def login(self, page: Page, correo: str) -> None:
        page.goto(BASE+'/tramite')
        page.get_by_role('heading',name='Soy personal',exact=True).click()
        page.locator('input[name=correo]').fill(correo)
        page.locator('input[name=password]').fill(CredencialesLocales.password())
        with page.expect_response(lambda r:r.request.method == 'POST' and urlparse(r.url).path == '/api/tramite/v1/sesion') as pending:
            page.get_by_role('button',name='Entrar',exact=True).click()
        response=pending.value
        if not response.ok or response.json().get('puesto') != 'uippe':
            raise RuntimeError(f'No se inició sesión con UIPPE: HTTP {response.status}.')
        page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")

    def indicadores(self, page: Page) -> None:
        datos=api_get(page,'/indicadores')
        filas=[f for f in datos if f.get('programa') == 'CC']
        if len(filas)!=1: raise RuntimeError('La API no devolvió un único indicador de CC.')
        esperado=filas[0]
        page.goto(BASE+'/tramite/indicadores')
        page.get_by_role('heading',name='Indicadores del ejercicio',exact=True).wait_for()
        renglon=page.get_by_role('row').filter(has_text='Capturando Carbono')
        renglon.wait_for(timeout=15000)
        valores=[c.strip() for c in renglon.locator('td').all_text_contents()]
        esperado_ui=['Capturando Carbono',str(esperado['beneficiario']),str(esperado['lista_espera']),str(esperado['fuera'])]
        self.evidencia.resultado['indicadores_cc']={'api':esperado,'pantalla':valores}
        self.evidencia.captura(page,'indicadores_cc')
        if valores != esperado_ui:
            self.evidencia.registrar('Indicadores CC','FAIL',f'Esperado {esperado_ui}; observado {valores}.')
        else:
            self.evidencia.registrar('Indicadores CC','PASS',f'La tabla coincide con la API: {valores}.')

    def ejecutar(self,page: Page,identificador: int | None) -> None:
        self.indicadores(page)
        try:
            self.documental.ejecutar(page,identificador)
        except RuntimeError as exc:
            page.goto(BASE+'/tramite/archivo')
            page.get_by_role('heading',name='Expedientes del cierre',exact=True).wait_for()
            self.evidencia.captura(page,'expedientes_cierre')
            self.evidencia.registrar('Expedientes de cierre','BLOCKED',str(exc))
            print('Indicadores revisados; no hay expediente ficticio elegible para la parte documental.',flush=True)

    def run(self) -> None:
        logging.basicConfig(level=logging.INFO,format='%(levelname)s: %(message)s')
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--correo',default='uippe@example.test')
        parser.add_argument('--id',type=int,help='ID del expediente CC ficticio cerrado')
        args=parser.parse_args()
        if not args.correo.lower().endswith('@example.test'): raise SystemExit('Solo se permiten cuentas ficticias @example.test.')
        self.evidencia.carpeta.mkdir(parents=True)
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=False)
                try:
                    page=browser.new_page(viewport={'width':1440,'height':1100})
                    page.set_default_timeout(5000)
                    self.documental.seguridad(page)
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
            if os.environ.get('CC_FLUJO_UIPPE_RESULTADO'):
                Path(os.environ['CC_FLUJO_UIPPE_RESULTADO']).write_text(datos,encoding='utf-8')
            print(f'Evidencia: {self.evidencia.carpeta}')
        if any(x['estado'] in ('FAIL','BLOCKED') for x in self.evidencia.resultado['resultados']): raise SystemExit(1)
