"""Infraestructura compartida para las áreas finales del trámite local."""
import argparse
import json
import logging
import os
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import Page, sync_playwright

from cc_automation.areas.delegacion import DelegacionAutomation
from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.comun.modelos import BASE, ROOT


@dataclass(frozen=True)
class ConfiguracionAreaFinal:
    nombre: str
    puesto: str
    variable: str
    programa: str


class AreaFinalAutomation:
    """Sesión local, evidencia y restricciones comunes a cada área."""
    def __init__(self, configuracion: ConfiguracionAreaFinal) -> None:
        self.configuracion = configuracion
        self.evidencia = DelegacionAutomation()
        self.evidencia.carpeta = ROOT / 'evidencias' / configuracion.programa / configuracion.nombre / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.ruta_autorizada: str | None = None

    @staticmethod
    def ficticio(fila: dict, programa: str) -> bool:
        predio = str(fila.get('nombre_predio') or '').casefold()
        return any(clave in predio for clave in ('ficticio', 'ficticia', f'{programa.lower()}-test', 'demo-predio', 'predio de prueba'))

    def seguridad(self, page: Page) -> None:
        def ruta(route):
            req = route.request
            url = urlparse(req.url)
            if url.scheme not in ('http', 'https') or url.hostname not in ('localhost', '127.0.0.1', '::1'):
                return route.abort()
            if req.method not in ('GET', 'HEAD', 'OPTIONS'):
                sesion = req.method == 'POST' and url.path == '/api/tramite/v1/sesion'
                permitido = req.method == 'POST' and url.path == self.ruta_autorizada
                if permitido:
                    self.ruta_autorizada = None
                if not (sesion or permitido):
                    return route.fulfill(status=403, content_type='application/json', body='{"detail":"Operación no autorizada para esta prueba"}')
            return route.continue_()
        page.route('**/*', ruta)
        page.on('response', lambda r: self.evidencia.resultado['errores_http'].append({'estado': r.status, 'url': r.url.split('?')[0]}) if r.status >= 400 else None)

    def login(self, page: Page, correo: str) -> None:
        page.goto(BASE + '/tramite')
        page.get_by_role('heading', name='Soy personal', exact=True).click()
        page.locator('input[name=correo]').fill(correo)
        page.locator('input[name=password]').fill(CredencialesLocales.password())
        with page.expect_response(lambda r: r.request.method == 'POST' and urlparse(r.url).path == '/api/tramite/v1/sesion') as pendiente:
            page.get_by_role('button', name='Entrar', exact=True).click()
        respuesta = pendiente.value
        if not respuesta.ok or respuesta.json().get('puesto') != self.configuracion.puesto:
            raise RuntimeError(f'No se inició sesión como {self.configuracion.puesto}: HTTP {respuesta.status}.')
        page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")

    def ejecutar(self, page: Page, identificador: int | None) -> None:
        raise NotImplementedError

    def run(self) -> None:
        logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
        parser = argparse.ArgumentParser(description=self.__doc__)
        parser.add_argument('--correo', default=f'{self.configuracion.puesto}@example.test')
        parser.add_argument('--id', type=int, help='ID de solicitud ficticia')
        args = parser.parse_args()
        if not args.correo.lower().endswith('@example.test') or (args.id is not None and args.id <= 0):
            parser.error('Se requiere una cuenta @example.test y un ID positivo.')
        self.evidencia.carpeta.mkdir(parents=True)
        try:
            with sync_playwright() as playwright:
                browser = playwright.chromium.launch(headless=False)
                try:
                    page = browser.new_page(viewport={'width': 1440, 'height': 1100})
                    page.set_default_timeout(10000)
                    self.seguridad(page)
                    self.login(page, args.correo)
                    self.ejecutar(page, args.id)
                except Exception:
                    try:
                        self.evidencia.captura(page, 'error')
                    except Exception:
                        pass
                    raise
                finally:
                    browser.close()
        except Exception as exc:
            logging.error('Ejecución bloqueada: %s', exc)
            self.evidencia.registrar('Ejecución', 'BLOCKED', str(exc))
        finally:
            datos = json.dumps(self.evidencia.resultado, ensure_ascii=False, indent=2)
            (self.evidencia.carpeta / 'resultado.json').write_text(datos, encoding='utf-8')
            destino = os.environ.get(self.configuracion.variable)
            if destino:
                Path(destino).write_text(datos, encoding='utf-8')
            print(f'Evidencia: {self.evidencia.carpeta}', flush=True)
        if any(item['estado'] in ('FAIL', 'BLOCKED') for item in self.evidencia.resultado['resultados']):
            raise SystemExit(1)
