"""Infraestructura compartida para áreas de cierre de los cinco programas (solo instancia local)."""
import argparse
import json
import logging
import os
import re
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import Page, sync_playwright
from cc_automation.areas.delegacion import DelegacionAutomation
from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.comun.modelos import BASE, ROOT

PROGRAMAS = ('CC', 'PSA', 'RHF', 'PS', 'MFS')


def local(url):
    u, b = urlparse(url), urlparse(BASE)
    return (u.scheme in ('http', 'https') and u.hostname in ('localhost', '127.0.0.1', '::1')
            and (u.scheme, u.netloc) == (b.scheme, b.netloc))


def ficticio(fila, programa):
    return (programa in PROGRAMAS and fila.get('programa') == programa and
            bool(re.fullmatch(rf'PREDIO FICTICIO {programa}-TEST-\d{{2}}', str(fila.get('nombre_predio') or '').strip(), re.I)))


def identidad(fila, programa, identificador, convocatoria=None):
    if (not ficticio(fila, programa) or fila.get('id') != identificador or
            (convocatoria is not None and fila.get('convocatoria_id') != convocatoria)):
        raise RuntimeError('El detalle no coincide con el expediente ficticio seleccionado.')
    return fila


def seleccionar_expediente(filas, programa, identificador, convocatoria=None):
    if not isinstance(filas, list) or identificador is None or identificador <= 0:
        raise RuntimeError('Se requiere una lista válida y un ID explícito positivo.')
    candidatas = [f for f in filas if f.get('id') == identificador]
    if len(candidatas) != 1:
        raise RuntimeError(f'Expediente {identificador} no disponible de forma única para este rol. Verifica las precondiciones del trámite.')
    fila = identidad(candidatas[0], programa, identificador, convocatoria)
    iguales = [f for f in filas if f.get('programa') == programa and f.get('convocatoria_id') == fila.get('convocatoria_id')
               and str(f.get('nombre_predio') or '').strip().casefold() == str(fila.get('nombre_predio') or '').strip().casefold()]
    if len(iguales) != 1:
        raise RuntimeError('Escenario duplicado; no se permite operar.')
    return fila


@dataclass(frozen=True)
class ConfiguracionAreaFinal:
    nombre: str
    puesto: str
    variable: str
    programa: str = 'CC'


class AreaFinalAutomation:
    programas = PROGRAMAS

    def __init__(self, configuracion):
        self.configuracion = configuracion
        self.programa = configuracion.programa
        self.convocatoria = None
        self.identificador = None
        self.evidencia = DelegacionAutomation()
        self.ruta_autorizada = None

    ficticio = staticmethod(ficticio)

    def expediente_local(self, identificador):
        # La consulta del orquestador es exclusivamente de lectura.
        from cc_automation.orquestador import FlujoIntegral
        r = FlujoIntegral()
        r.programa = self.programa
        return seleccionar_expediente(r.filas(), self.programa, identificador, self.convocatoria)

    def seguridad(self, page):
        if not local(BASE):
            raise RuntimeError('Solo se permite la instancia local.')
        def ruta(route):
            req = route.request
            if not local(req.url):
                return route.abort()
            if req.method not in ('GET', 'HEAD', 'OPTIONS'):
                path = urlparse(req.url).path
                sesion = req.method == 'POST' and path == '/api/tramite/v1/sesion'
                permitido = req.method == 'POST' and path == self.ruta_autorizada
                if permitido:
                    self.ruta_autorizada = None
                if not (sesion or permitido):
                    return route.fulfill(status=403, content_type='application/json', body='{"detail":"Operación no autorizada"}')
            return route.continue_()
        page.route('**/*', ruta)
        page.on('response', lambda r: self.evidencia.resultado['errores_http'].append({'estado': r.status, 'url': urlparse(r.url).path}) if r.status >= 400 else None)

    def login(self, page, correo):
        page.goto(BASE + '/tramite')
        page.get_by_role('heading', name='Soy personal', exact=True).click()
        page.locator('input[name=correo]').fill(correo)
        page.locator('input[name=password]').fill(CredencialesLocales.password())
        with page.expect_response(lambda r: local(r.url) and r.request.method == 'POST' and urlparse(r.url).path == '/api/tramite/v1/sesion') as pending:
            page.get_by_role('button', name='Entrar', exact=True).click()
        r = pending.value
        if not r.ok or r.json().get('puesto') != self.configuracion.puesto:
            raise RuntimeError(f'No se confirmó el rol {self.configuracion.puesto}: HTTP {r.status}.')
        page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")

    def ejecutar(self, page, identificador):
        raise NotImplementedError

    def run(self):
        parser = argparse.ArgumentParser(description=self.__doc__)
        parser.add_argument('--programa', type=str.upper, choices=PROGRAMAS, default=self.configuracion.programa)
        parser.add_argument('--correo', default=f'{self.configuracion.puesto}@example.test')
        parser.add_argument('--id', type=int, required=True)
        parser.add_argument('--convocatoria-id', type=int)
        args = parser.parse_args()
        if args.id <= 0 or (args.convocatoria_id is not None and args.convocatoria_id <= 0) or not args.correo.lower().endswith('@example.test') or not local(BASE):
            parser.error('Instancia local, identificadores positivos y cuenta ficticia requeridos.')
        self.programa, self.convocatoria, self.identificador = args.programa, args.convocatoria_id, args.id
        self.evidencia.carpeta = Path(ROOT) / 'evidencias' / self.programa / self.configuracion.nombre / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.evidencia.carpeta.mkdir(parents=True)
        self.evidencia.resultado.update({'programa': self.programa, 'solicitud_id': args.id, 'persistencia_verificada': False})
        try:
            if self.programa not in self.programas:
                raise RuntimeError('El módulo productivo no ofrece esta operación para el programa; aplicabilidad normativa no verificada.')
            fila = self.expediente_local(args.id)
            self.convocatoria = fila['convocatoria_id']
            self.evidencia.resultado['convocatoria_id'] = self.convocatoria
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=False)
                try:
                    page = browser.new_page(viewport={'width': 1440, 'height': 1100}, service_workers='block')
                    page.set_default_timeout(10000)
                    self.seguridad(page)
                    self.login(page, args.correo)
                    self.ejecutar(page, args.id)
                except Exception:
                    try: self.evidencia.captura(page, 'error')
                    except Exception: pass
                    raise
                finally:
                    browser.close()
        except Exception as exc:
            logging.error('Ejecución bloqueada: %s', exc)
            self.evidencia.registrar('Ejecución', 'BLOCKED', str(exc) or type(exc).__name__)
        finally:
            datos = json.dumps(self.evidencia.resultado, ensure_ascii=False, indent=2)
            (self.evidencia.carpeta / 'resultado.json').write_text(datos, encoding='utf-8')
            variable = self.configuracion.variable
            destino = os.environ.get(f'{self.programa}_{variable.removeprefix("CC_")}') or os.environ.get(variable)
            if destino:
                ruta = Path(destino); ruta.parent.mkdir(parents=True, exist_ok=True); ruta.write_text(datos, encoding='utf-8')
            print(f'Evidencia: {self.evidencia.carpeta}', flush=True)
        if any(item['estado'] in ('FAIL', 'BLOCKED') for item in self.evidencia.resultado['resultados']) or not self.evidencia.resultado.get('persistencia_verificada'):
            raise SystemExit(1)
