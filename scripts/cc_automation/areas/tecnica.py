"""Visual entry of technical assessments for fictional applications for all five programs."""
import argparse
import json
import logging
import os
import re
from datetime import datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen
from playwright.sync_api import sync_playwright
from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.areas.delegacion import DelegacionAutomation
from cc_automation.comun.modelos import BASE, ROOT
from cc_automation.comun.registro_solicitante import api_get

LOG = logging.getLogger(__name__)

class TecnicaAutomation:
    def __init__(self) -> None:
        self.evidencia = DelegacionAutomation()
        self.programa = 'CC'
        self.evidencia.carpeta = ROOT / 'evidencias' / self.programa / 'area_tecnica' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.control = {'solicitud_id': None, 'autorizar': False, 'terminar': False, 'registrado': False, 'en_curso': False}

    def seguridad(self, page) -> None:
        def ruta(route):
            request = route.request
            url = urlparse(request.url)
            if url.hostname not in ('localhost', '127.0.0.1', '::1') or (url.scheme,url.netloc) != (urlparse(BASE).scheme,urlparse(BASE).netloc):
                return route.abort()
            if request.method not in ('GET', 'HEAD', 'OPTIONS'):
                sesion = request.method == 'POST' and url.path == '/api/tramite/v1/sesion'
                dictamen = (request.method == 'POST' and self.control['autorizar'] and not self.control['registrado'] and not self.control['en_curso'] and
                            url.path == f"/api/tramite/v1/solicitudes/{self.control['solicitud_id']}/dictamen-tecnico")
                if dictamen:
                    self.control['en_curso'] = True
                    self.control['autorizar'] = False
                if not (sesion or dictamen):
                    return route.fulfill(status=403, content_type='application/json', body=json.dumps({'detail': 'Operación bloqueada. Confirma el dictamen en el navegador.'}))
            return route.continue_()
        page.route('**/*', ruta)
        def respuesta(r):
            if r.status >= 400:
                self.evidencia.resultado['errores_http'].append({'estado': r.status, 'url': r.url.split('?')[0]})
            if (r.request.method == 'POST' and urlparse(r.url).path ==
                    f"/api/tramite/v1/solicitudes/{self.control['solicitud_id']}/dictamen-tecnico"):
                self.control['en_curso'] = False
                if r.ok:
                    self.control['registrado'] = True
                    self.control['autorizar'] = False

        page.on('response', respuesta)

    def revision_manual(self, page) -> None:
        def autorizar(source, accion):
            if accion == 'registrar':
                if self.control['registrado'] or self.control['en_curso']:
                    return False
                self.control['autorizar'] = True
            elif accion == 'terminar': self.control['terminar'] = True
            return True

        page.expose_binding('cc_tecnica_accion', autorizar)
        page.evaluate(r'''() => {
          let reentrada = false;
          const confirmar = (titulo, texto, continuar) => {
            const fondo = document.createElement('div');
            fondo.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:2147483647;display:grid;place-items:center';
            const caja = document.createElement('div');
            caja.style.cssText = 'background:white;color:#173b2c;padding:24px;border-radius:8px;max-width:460px;font:16px sans-serif';
            const h = document.createElement('h2'); h.textContent = titulo;
            const p = document.createElement('p'); p.textContent = texto;
            const no = document.createElement('button'); no.type = 'button'; no.textContent = 'Cancelar';
            const si = document.createElement('button'); si.type = 'button'; si.textContent = 'Confirmar';
            no.style.cssText = si.style.cssText = 'margin:10px;padding:10px';
            no.onclick = () => fondo.remove();
            si.onclick = async () => { fondo.remove(); await continuar(); };
            caja.append(h,p,no,si); fondo.append(caja); document.body.append(fondo);
          };
          document.addEventListener('click', e => {
            const boton = e.target.closest('button');
            if (!boton || reentrada || boton.textContent.trim() !== 'Registrar dictamen') return;
            e.preventDefault(); e.stopImmediatePropagation();
            confirmar('Registrar dictamen técnico', '¿Autorizas registrar este dictamen de prueba?', async () => {
              if (!(await window.cc_tecnica_accion('registrar'))) return;
              reentrada = true; boton.click(); reentrada = false;
            });
          }, true);
          const terminar = document.createElement('button');
          terminar.type = 'button'; terminar.textContent = 'Terminar revisión';
          terminar.style.cssText = 'position:fixed;right:20px;bottom:20px;z-index:2147483646;padding:12px;background:#214f3d;color:white;border:0;border-radius:6px;cursor:pointer';
          terminar.onclick = () => window.cc_tecnica_accion('terminar');
          document.body.append(terminar);
        }''')
        print('Revisa la captura en Chromium. Puedes registrar el dictamen o terminar la revisión desde el navegador.', flush=True)
        while not self.control['terminar'] and not page.is_closed():
            try: page.wait_for_timeout(250)
            except Exception:
                if not page.is_closed(): raise

    def login(self, page, correo: str) -> None:
        page.goto(BASE + '/tramite')
        page.get_by_role('heading', name='Soy personal', exact=True).click()
        page.locator('input[name=correo]').fill(correo)
        page.locator('input[name=password]').fill(CredencialesLocales.password())
        with page.expect_response(lambda r: r.request.method == 'POST' and urlparse(r.url).path.endswith('/sesion')) as response:
            page.get_by_role('button', name='Entrar', exact=True).click()
        r = response.value
        if not r.ok or r.json().get('puesto') != 'area_tecnica':
            raise RuntimeError(f'No se inició sesión con la cuenta de Área Técnica: HTTP {r.status}.')
        page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")

    def ejecutar(self, page, identificador: int | None) -> None:
        filas = api_get(page, '/solicitudes')
        from cc_automation.comun.area_final import seleccionar_expediente, identidad
        from cc_automation.orquestador import FlujoIntegral
        contexto = FlujoIntegral(); contexto.programa = self.programa
        bd = seleccionar_expediente(contexto.filas(), self.programa, identificador, self.convocatoria)
        filas = [seleccionar_expediente(filas, self.programa, identificador, bd["convocatoria_id"])]
        elegibles = [f for f in filas if f.get('estado') == 'dictaminada_juridico' and f.get('dictamen_juridico') == 'procedente' and not f.get('dictamen_tecnico')]
        if not elegibles:
            estados = [{'id': f.get('id'), 'estado': f.get('estado'), 'juridico': f.get('dictamen_juridico')} for f in filas]
            self.evidencia.resultado['expedientes_ficticios'] = estados
            raise RuntimeError(f'No hay expediente {self.programa} ficticio con dictamen jurídico procedente y sin dictamen técnico. Estados: {estados}')
        seleccionado = sorted(elegibles, key=lambda f: f['id'])[0]
        fila = api_get(page, f"/solicitudes/{seleccionado['id']}")
        identidad(fila, self.programa, seleccionado['id'], seleccionado.get('convocatoria_id'))
        if (fila.get('id') != seleccionado['id'] or fila.get('programa') != self.programa
                or fila.get('estado') != 'dictaminada_juridico' or fila.get('dictamen_juridico') != 'procedente'
                or fila.get('dictamen_tecnico')):
            raise RuntimeError('El detalle ya no coincide con el expediente elegible; no se autorizarán escrituras.')
        self.evidencia.resultado.update({'programa': self.programa, 'solicitud_id': fila['id'], 'estado_inicial': fila['estado']})
        self.control['solicitud_id'] = fila['id']
        token = page.evaluate("localStorage.getItem('fepi_tramite_token')")
        page.goto(f"{BASE}/tramite/solicitudes/{fila['id']}")
        formulario = page.locator('form.bloque').filter(has=page.get_by_role('heading', name='Dictamen técnico', exact=True))
        formulario.wait_for()
        validacion = fila.get('validacion_superficie') or {}
        candidatos = [v for v in (validacion.get('comprobada'), validacion.get('declarada'), (fila.get('datos_tecnicos') or {}).get('superficie_total')) if v is not None and str(v).strip()]
        try: superficies = [Decimal(str(valor)) for valor in candidatos]
        except (InvalidOperation, ValueError): raise RuntimeError('La superficie del expediente no es válida.') from None
        if not superficies or any(not v.is_finite() or v <= 0 for v in superficies): raise RuntimeError('No hay superficie positiva utilizable en el expediente.')
        superficie = min(superficies)
        campo = formulario.get_by_label('Superficie técnicamente factible (ha)', exact=True)
        campo.fill(str(superficie))
        if self.programa == 'MFS':
            print('MFS: completa manualmente superficie arbolada, ANP federal, aprovechamiento permitido y sobreposición. No se inventan resultados de gabinete.', flush=True)
            for etiqueta in ('Superficie arbolada factible (ha)', 'ANP federal', 'El aprovechamiento está permitido', 'Sobreposición con otro predio o programa'):
                formulario.get_by_label(etiqueta, exact=True).wait_for()
        formulario.get_by_role('radio', name='Factible', exact=True).check()
        if Decimal(campo.input_value()) != superficie: raise RuntimeError('La superficie mostrada difiere de la capturada.')
        self.evidencia.resultado.update({'superficie_capturada': str(superficie), 'origen_superficie': 'mínimo de superficies disponibles', 'marca': 'factible'})
        self.evidencia.captura(page, 'dictamen_tecnico')
        self.evidencia.registrar('Captura de Área Técnica', 'NOT_VERIFIED', 'Superficie y marca de prueba seleccionadas en pantalla.')
        self.evidencia.registrar('Factibilidad', 'NOT_VERIFIED', 'Selección sintética para probar la interfaz; no constituye dictamen ni evaluación real.')
        if not validacion.get('comprobada'):
            self.evidencia.registrar('Visita de campo', 'NOT_VERIFIED', 'La superficie capturada procede de la declaración, no de una medición comprobada.')
        self.revision_manual(page)
        self.control['autorizar'] = False
        try:
            req = Request(f"{BASE}/api/tramite/v1/solicitudes/{fila['id']}", headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'})
            with urlopen(req, timeout=15) as respuesta: actual = json.load(respuesta)
            self.evidencia.resultado.update({'estado_final': actual.get('estado'), 'dictamen_tecnico': actual.get('dictamen_tecnico')})
            if (actual.get('id') == fila['id'] and actual.get('programa') == self.programa
                    and actual.get('estado') == 'dictaminada_tecnico'
                    and actual.get('dictamen_tecnico') in ('factible', 'no_factible')):
                self.evidencia.resultado['persistencia_verificada'] = True
                self.evidencia.registrar('Dictamen registrado', 'PASS', f"Estado: {actual.get('estado')}; resultado: {actual.get('dictamen_tecnico')}.")
            else:
                self.evidencia.registrar('Dictamen registrado', 'BLOCKED', 'No se registró un dictamen técnico durante la revisión.')
        except Exception as exc:
            self.evidencia.registrar('Verificación final', 'BLOCKED', str(exc))

    def run(self) -> None:
        logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--correo', default='area_tecnica@example.test')
        parser.add_argument('--id', type=int, help='ID del expediente ficticio')
        parser.add_argument('--convocatoria-id', type=int)
        parser.add_argument('--programa', type=str.upper, choices=('CC', 'PSA', 'RHF', 'PS', 'MFS'), default='CC')
        args = parser.parse_args()
        if args.id is not None and args.id <= 0:
            parser.error('--id debe ser positivo')
        if args.id is None:
            parser.error('Se requiere --id explícito')
        self.programa = args.programa
        self.convocatoria = args.convocatoria_id
        if self.convocatoria is not None and self.convocatoria <= 0: parser.error('Convocatoria positiva requerida.')
        self.evidencia.carpeta = ROOT / 'evidencias' / self.programa / 'area_tecnica' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.evidencia.resultado['programa'] = self.programa
        if not args.correo.lower().endswith('@example.test'): raise SystemExit('Solo se permiten cuentas ficticias @example.test.')
        self.evidencia.carpeta.mkdir(parents=True)
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=False)
                try:
                    page = browser.new_page(viewport={'width': 1440, 'height': 1100})
                    page.set_default_timeout(5000)
                    self.seguridad(page)
                    self.login(page, args.correo)
                    self.ejecutar(page, args.id)
                except Exception:
                    try: self.evidencia.captura(page, 'error')
                    except Exception: pass
                    raise
                finally: browser.close()
        except Exception as exc:
            LOG.error('Ejecución bloqueada: %s', exc)
            self.evidencia.registrar('Ejecución', 'BLOCKED', str(exc))
        finally:
            datos = json.dumps(self.evidencia.resultado, ensure_ascii=False, indent=2)
            (self.evidencia.carpeta / 'resultado.json').write_text(datos, encoding='utf-8')
            destino = os.environ.get(f'{self.programa}_FLUJO_TECNICA_RESULTADO') or os.environ.get('CC_FLUJO_TECNICA_RESULTADO')
            if destino:
                Path(destino).write_text(datos, encoding='utf-8')
            print(f'Evidencia: {self.evidencia.carpeta}')
        if any(x['estado'] in ('FAIL', 'BLOCKED') for x in self.evidencia.resultado['resultados']): raise SystemExit(1)
