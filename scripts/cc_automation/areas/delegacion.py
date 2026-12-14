"""Delegación Regional: recepción, visita e informe de prueba para cinco programas.

Solo instancia local y expedientes ficticios. Las escrituras ocurren desde la UI,
por clic manual en los controles originales, sin interceptar el guardado ni
reintentar escrituras. Se observan respuestas y se verifica por API.
Etapa 4: selección y persistencia obligatorias de shapefile y evidencia PDF.
Etapa 5: auditoría exclusivamente de lectura; no se recuperan archivos aquí.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import select
import sys
import time
from collections import Counter
from datetime import date, datetime, timedelta
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import Request, urlopen

from playwright.sync_api import sync_playwright
from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.comun.geometria import generar
from cc_automation.comun.flujo import pdf_ficticio
from cc_automation.comun.registro_solicitante import api_get

ROOT = Path(__file__).resolve().parents[2]
BASE = 'http://localhost:8080'
API = '/api/tramite/v1'
PROGRAMAS = ('CC', 'PSA', 'RHF', 'PS', 'MFS')
NOTA = 'PRUEBA DE SOFTWARE: datos y documentos sintéticos; sin validez oficial.'
VISITA = [('POST', 'informe-visita/shapefile'), ('PUT', 'validacion-superficie'),
          ('POST', 'validacion-superficie/evidencia'), ('PUT', 'informe-visita')]
RECEPCION = {'simulada': ('POST', 'comprobante'), 'correccion': ('POST', 'correccion')}


def numero(v):
    try:
        n = float(v)
        return n if math.isfinite(n) else None
    except (ValueError, TypeError):
        return None


def positivo(datos, clave):
    return (numero(datos.get(clave)) or 0) > 0


def ficticia(fila, programa):
    nombre = str(fila.get('nombre_predio') or '').strip()
    if fila.get('programa') != programa:
        return False
    if re.fullmatch(rf'PREDIO FICTICIO {programa}-TEST-\d{{2,}}', nombre, re.I):
        return True
    return programa == 'CC' and any(k in nombre.casefold() for k in ('ficticio', 'ficticia', 'demo-predio', 'predio de prueba'))


def poligono_campo_valido(detalle):
    campo = detalle.get('poligono_visita')
    return (isinstance(campo, dict) and (numero(campo.get('superficie_ha')) or 0) > 0
            and isinstance(campo.get('vertices'), list) and len(campo['vertices']) >= 3)


def auditar_archivos_visita(detalle, respuesta):
    """Verifica evidencia de etapa 4; el diagnóstico de etapa 5 no la sustituye."""
    informe = respuesta.get('informe') or {}
    documentos = respuesta.get('documentos') or []
    asociados = set(informe.get('documentos') or [])
    evidencias = [d['id'] for d in documentos if d.get('clase') == 'evidencia_visita']
    diagnosticos = [d['id'] for d in documentos if d.get('clase') == 'informe_visita_diagnostico']
    minutas = [d['id'] for d in documentos if d.get('clase') == 'minuta_visita']
    return {
        'poligono_persistido': poligono_campo_valido(detalle),
        'evidencia_etapa4': evidencias,
        'evidencia_etapa4_asociada': [i for i in evidencias if i in asociados],
        'evidencia_etapa4_sin_asociar': [i for i in evidencias if i not in asociados],
        'diagnosticos_previos_etapa5': diagnosticos,
        'minutas': minutas,
    }


class DelegacionAutomation:
    def __init__(self):
        self.programa = 'CC'
        self.convocatoria_id = None
        self.resultado = {'resultados': [], 'errores_http': [], 'capturas': [],
                          'estado_final': 'NOT_VERIFIED', 'persistencia_verificada': False,
                          'peticiones_visita': [], 'peticiones': []}
        self.ident = None
        self.esperado = {}
        self.operaciones = []
        self.en_curso = set()
        self.ultima_actividad = 0.0
        self.resultado['fallos_red'] = []
        self.resultado['observaciones_guardado'] = []
        self.resultado['modo_escritura'] = 'UI original; observación pasiva'
        self.solo_lectura = False

    def registrar(self, etapa, estado, detalle):
        self.resultado['resultados'].append(dict(etapa=etapa, estado=estado, detalle=str(detalle)))
        print(f'[{estado}] {etapa}: {detalle}', flush=True)

    def captura(self, page, nombre):
        path = self.carpeta / f'{nombre}.png'
        page.screenshot(path=str(path), full_page=True)
        self.resultado['capturas'].append(str(path))

    def seguridad(self, page):
        """Observación pasiva. No instala page.route durante una prueba de guardado."""
        def clave(req):
            u = urlparse(req.url)
            prefijo = f'{API}/solicitudes/{self.ident}/'
            if (self.ident is None or u.hostname not in ('localhost', '127.0.0.1', '::1')
                    or req.method in ('GET', 'HEAD', 'OPTIONS') or not u.path.startswith(prefijo)):
                return None
            ruta = u.path[len(prefijo):]
            if ruta == 'validacion-superficie/calcular':
                return None  # Consulta sin persistencia.
            return req.method, ruta

        def solicitud(req):
            k = clave(req)
            if k:
                self.en_curso.add(req)
                self.ultima_actividad = time.monotonic()
                print(f'[HTTP] {k[0]} {k[1]}', flush=True)

        def respuesta(r):
            k = clave(r.request)
            if r.status >= 400:
                self.resultado['errores_http'].append({'estado': r.status, 'url': urlparse(r.url).path,
                                                      'metodo': r.request.method})
            if k:
                item = {'metodo': k[0], 'ruta': k[1], 'estado': r.status}
                self.resultado['peticiones'].append(item)
                if k[1].startswith(('informe-visita', 'validacion-superficie')):
                    self.resultado['peticiones_visita'].append(item)
                self.ultima_actividad = time.monotonic()
                print(f'[HTTP {r.status}] {k[0]} {k[1]}', flush=True)

        def terminada(req):
            if req in self.en_curso:
                self.en_curso.discard(req)
                self.ultima_actividad = time.monotonic()

        def fallida(req):
            k = clave(req)
            if k:
                self.resultado['fallos_red'].append({'metodo': k[0], 'ruta': k[1], 'detalle': req.failure})
                print(f'[RED] {k}: {req.failure}', flush=True)
            terminada(req)

        page.on('request', solicitud)
        page.on('response', respuesta)
        page.on('requestfinished', terminada)
        page.on('requestfailed', fallida)

    def activar_solo_lectura(self, page):
        """Solo para informe, datos previos o error. Nunca en una visita nueva."""
        if self.solo_lectura or page.is_closed():
            return
        def route(r):
            req = r.request
            u = urlparse(req.url)
            if req.method in ('GET', 'HEAD', 'OPTIONS') or (
                self.resultado.get('etapa') != 'informe' and req.method == 'POST'
                and u.path == f'{API}/solicitudes/{self.ident}/validacion-superficie/calcular'
            ):
                return r.continue_()
            return r.fulfill(status=403, content_type='application/json',
                             body=json.dumps({'detail': 'Modo consulta: no se realizan escrituras.'}))
        page.route('**/*', route)
        self.solo_lectura = True

    def login(self, page, correo):
        page.goto(BASE + '/tramite')
        page.get_by_role('heading', name='Soy personal', exact=True).click()
        page.locator('input[name="correo"]').fill(correo)
        page.locator('input[name="password"]').fill(CredencialesLocales.password())
        with page.expect_response(lambda r: r.request.method == 'POST' and urlparse(r.url).path == API + '/sesion') as pending:
            page.get_by_role('button', name='Entrar', exact=True).click()
        r = pending.value
        if not r.ok or r.json().get('puesto') != 'delegacion':
            raise RuntimeError(f'Sesión de Delegación no confirmada: HTTP {r.status}')
        page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")
        return r.json()

    def seleccionar(self, page, cuenta, ident):
        if not cuenta.get('delegacion'):
            raise RuntimeError('Cuenta sin delegación asignada.')
        filas = [f for f in api_get(page, '/solicitudes') if ficticia(f, self.programa)
                 and f.get('delegacion') == cuenta['delegacion']
                 and (self.convocatoria_id is None or f.get('convocatoria_id') == self.convocatoria_id)
                 and (ident is None or f.get('id') == ident)]
        if len(filas) != 1:
            raise RuntimeError(f'Selección no inequívoca ({len(filas)} expedientes). Comprueba ID, convocatoria y cuenta regional.')
        return filas[0]

    @staticmethod
    def llenar(scope, etiqueta, valor):
        c = scope.get_by_label(etiqueta, exact=True)
        # React puede actualizar el texto interno de un textarea controlado al
        # escribir. Playwright vuelve a resolver get_by_label en cada operación
        # y la etiqueta envolvente puede dejar de coincidir de forma exacta.
        if c.evaluate('e => e.tagName') == 'TEXTAREA':
            c = scope.locator('label').filter(
                has_text=re.compile(r'^\s*' + re.escape(etiqueta))
            ).locator('textarea')
            if c.count() != 1:
                raise RuntimeError(f'No se identificó un textarea inequívoco para {etiqueta}.')
        c.fill(str(valor))
        from playwright.sync_api import expect
        expect(c).to_have_value(str(valor), timeout=10000)

    @staticmethod
    def opcion(scope, etiqueta, valor):
        c = scope.locator('label').filter(has_text=re.compile(r'^\s*' + re.escape(etiqueta))).locator('select')
        c.select_option(value=valor)
        if c.input_value() != valor:
            raise RuntimeError(f'No se conservó la opción {etiqueta}.')

    def recepcion(self, page, fila, revision):
        if fila.get('estado') != 'enviada' or fila.get('folio'):
            raise RuntimeError('Recepción exige una solicitud enviada sin folio; no se repetirá.')
        detalle = api_get(page, f'/solicitudes/{self.ident}')
        if detalle.get('revision_delegacion'):
            raise RuntimeError('Hay revisión previa: no se sobrescribirá automáticamente.')
        page.get_by_role('button', name='Predio correcto', exact=True).click()
        n = 0
        for row in page.locator('li.doc-fila').all():
            boton = row.get_by_role('button', name='No aprobado' if revision == 'correccion' else 'Aprobado', exact=True)
            if boton.count() == 1:
                boton.click()
                if revision == 'correccion':
                    row.locator('textarea').fill(NOTA + ' Subsanación simulada.')
                n += 1
        if not n:
            raise RuntimeError('No se encontraron documentos revisables.')
        form = page.locator('form.bloque').filter(has=page.get_by_role('heading', name='Comprobante', exact=True))
        if revision == 'simulada':
            fecha = form.locator('input[type=date]')
            if fecha.count():
                if self.programa == 'MFS' and fecha.is_visible() and fecha.is_enabled() and fecha.get_attribute('required') is not None:
                    # La interfaz publicada exige fecha incluso para MFS. No se finge una visita.
                    raise RuntimeError('La UI de recepción exige fecha de visita para MFS, aunque su revisión es de gabinete. Revisar flujo productivo antes de continuar.')
                if self.programa != 'MFS':
                    operacion = date.fromisoformat(api_get(page, '/fecha-operacion')['valor'])
                    fecha.fill((operacion + timedelta(days=7)).isoformat())
                    self.resultado['fecha_visita_capturada'] = fecha.input_value()
            form.locator('textarea').fill(NOTA + ' Recepción simulada.')
        else:
            page.locator('form.bloque').filter(has=page.get_by_role('heading', name='Pedir corrección', exact=True)).locator('textarea').fill(NOTA + ' Subsanación simulada.')
        self.resultado.update(revision_simulada=revision, documentos_revisados=n)
        self.captura(page, 'recepcion')
        self.registrar('Captura de recepción', 'PASS', f'{n} documentos marcados en la interfaz; sin persistencia todavía.')
        def verificar():
            actual = self.leer(f'/solicitudes/{self.ident}')
            self.resultado.update(estado_final=actual.get('estado'), folio=actual.get('folio'))
            ok = self.secuencia_ok() and (actual.get('estado') == 'subsanacion' if revision == 'correccion' else actual.get('estado') == 'recibida' and bool(actual.get('folio')))
            self.resultado['persistencia_verificada'] = bool(ok)
            self.registrar('Recepción persistida', 'PASS' if ok else 'NOT_VERIFIED', f"Estado={actual.get('estado')}; folio={actual.get('folio')}")
        self.confirmar_ui(page, 'Guardar comprobante' if revision == 'simulada' else 'Pedir corrección', [RECEPCION[revision]], verificar)

    def mediciones(self, form, datos, area):
        p = self.programa
        esperado = {}
        def llenar(etiqueta, valor, clave=None, scope=form):
            self.llenar(scope, etiqueta, valor)
            if clave:
                esperado[clave] = str(valor)
        def opcion(etiqueta, valor, clave=None, scope=form):
            self.opcion(scope, etiqueta, valor)
            if clave:
                esperado[clave] = valor
        if p == 'CC':
            for sec in form.locator('section.tramo').all():
                for zona in ('Templada', 'Semiárida', 'Bosque tropical caducifolio'):
                    sec.get_by_label(zona, exact=True).check()
                for zona in sec.locator('.tramo-zona').all():
                    for etiqueta, valor in [('Densidad (%)', '70'), ('Edad (años)', '5'), ('Cobertura de bosque natural (%)', '10')]:
                        llenar(etiqueta, valor, scope=zona)
            opcion('Incendio esta temporada o la anterior', 'no', 'incendio')
            opcion('Otro pago por captura de carbono', 'no', 'compensacion_carbono')
        elif p == 'PSA':
            for zona in ('Bosque templado', 'Bosque tropical caducifolio', 'Vegetación semiárida'):
                form.get_by_label(zona, exact=True).set_checked(zona == 'Bosque templado')
            llenar('Cobertura arbolada (%)', '80')
            llenar('Superficie en cuenca alta (%)', '60', 'cuenca_alta')
            llenar('Superficie en cuenca media o baja (%)', '40', 'cuenca_media')
            for etiqueta, clave, valor in [('Tala clandestina','tala','no'), ('Plagas o enfermedades','plagas','no'), ('Incendio esta temporada o la anterior','incendio','no'), ('Cambio de uso de suelo forestal','cambio_suelo','no'), ('Corriente o cuerpo de agua','clase_agua','permanente')]:
                opcion(etiqueta, valor, clave)
        elif p == 'RHF':
            llenar('Cobertura arbórea (%)', '20', 'cobertura_copa')
            opcion('Cambio de uso de suelo forestal', 'no', 'cambio_suelo')
            opcion('Tipo de vegetación', 'Bosque templado', 'tipo_vegetacion')
            llenar('Polígono 1 (ha)', str(area))
            for anio in (2023, 2024, 2025):
                if positivo(datos, f'preservacion_{anio}'):
                    sec = form.locator('section.tramo').filter(has_text=re.compile(rf'Preservación {anio}'))
                    opcion('Zona climática', 'templada', scope=sec)
                    llenar('Sobrevivencia (%)', '85', scope=sec)
        elif p == 'PS':
            comercial = any(positivo(datos, k) for k in ('comercial','maderable','navideno','agave','celulosico','dendroenergeticos','follaje','biocombustible','agroforestal','otros'))
            if comercial:
                llenar('Polígonos del concepto I', '1', 'numero_poligonos')
                opcion('Preparación del terreno antes de plantar', 'si', 'preparacion_terreno')
                opcion('ANP federal', 'no', 'area_natural')
                opcion('Especie Pinus patula', 'si', 'pinus_patula')
            for anio in (2023, 2024, 2025):
                if positivo(datos, f'mantenimiento_{anio}'):
                    sec = form.locator('section.tramo').filter(has_text=re.compile(rf'Mantenimiento {anio}'))
                    llenar('Sobrevivencia (%)', '85', scope=sec)
            if positivo(datos, 'superficie_navidad'):
                opcion('Navideña en comercialización', 'no', 'comercializacion')
                opcion('Siniestro con baja de densidad', 'no', 'siniestro')
                llenar('Especie de la plantación navideña', 'Pinus ayacahuite', 'especies')
            if not comercial and not any(positivo(datos, k) for k in ('mantenimiento_2023','mantenimiento_2024','mantenimiento_2025','superficie_navidad')):
                raise RuntimeError('PS sin concepto de apoyo positivo: revisar datos técnicos persistidos.')
        else:
            raise RuntimeError('MFS no tiene mediciones de visita presencial.')
        self.esperado = esperado
        self.resultado['mediciones_esperadas'] = esperado

    def leer(self, ruta):
        req = Request(BASE + API + ruta, headers={'Authorization': 'Bearer ' + self.token, 'Accept': 'application/json'})
        with urlopen(req, timeout=15) as r:
            return json.load(r)

    def secuencia_ok(self):
        # El backend puede ejecutar varias solicitudes, en diferente orden según la UI.
        # Para el resultado final se exige éxito de la operación principal, no una
        # secuencia rígida ni ausencia de rechazos en un segundo intento voluntario.
        if not self.operaciones:
            return False
        final = self.operaciones[-1]
        return any((x['metodo'], x['ruta']) == final and 200 <= x['estado'] < 300
                   for x in self.resultado['peticiones'])

    def huella_persistencia(self):
        detalle = self.leer(f'/solicitudes/{self.ident}')
        huella = {k: detalle.get(k) for k in ('id', 'estado', 'folio', 'fecha_recepcion', 'revision_delegacion', 'poligono_visita')}
        huella['archivos'] = detalle.get('archivos') or []
        if self.resultado.get('etapa') in ('visita', 'informe'):
            r = self.leer(f'/solicitudes/{self.ident}/informe-visita')
            huella.update(informe=r.get('informe'), superficie=r.get('superficie'), documentos=r.get('documentos') or [])
        return huella

    @staticmethod
    def resumen_huella(huella):
        informe = huella.get('informe') or {}
        docs = huella.get('documentos') if 'documentos' in huella else huella.get('archivos')
        docs = [d for d in (docs or []) if isinstance(d, dict)]
        return {'estado': huella.get('estado'), 'folio': huella.get('folio'),
                'version_informe': informe.get('version'), 'estado_informe': informe.get('estado'),
                'documentos_por_clase': dict(Counter(str(d.get('clase')) for d in docs)),
                'documentos': [{'id': d.get('id'), 'clase': d.get('clase'), 'nombre': d.get('nombre')} for d in docs]}

    def esperar_usuario(self, page, mensaje, observar=None):
        """Mantiene vivo Playwright hasta Enter o cierre manual, sin hilos de input."""
        print(mensaje, flush=True)
        print('Cierra Chromium o pulsa Enter en la terminal para terminar la revisión.', flush=True)
        stdin_activo = True
        fin = False
        while not page.is_closed():
            if observar:
                observar()
            if not fin and stdin_activo:
                try:
                    if select.select([sys.stdin], [], [], 0)[0]:
                        linea = sys.stdin.readline()
                        if linea == '':
                            stdin_activo = False
                        else:
                            fin = True
                except (OSError, ValueError, TypeError):
                    stdin_activo = False
            if fin and not self.en_curso and (not self.ultima_actividad or time.monotonic() - self.ultima_actividad >= 1.0):
                break
            try:
                page.wait_for_timeout(200)
            except Exception:
                if not page.is_closed():
                    raise
        if observar:
            observar(forzar=True)

    def conservar_vista(self, page, mensaje):
        self.activar_solo_lectura(page)
        self.esperar_usuario(page, mensaje)

    def confirmar_ui(self, page, boton, operaciones, verificar):
        """El usuario guarda en el frontend original; ningún clic es interceptado."""
        self.operaciones = list(operaciones)
        inicial = self.huella_persistencia()
        self.resultado['persistencia_inicial'] = self.resumen_huella(inicial)
        ultimo_total = 0
        primeras = None

        def observar(forzar=False):
            nonlocal ultimo_total, primeras
            total = len(self.resultado['peticiones']) + len(self.resultado['fallos_red'])
            if total == ultimo_total or self.en_curso or (not forzar and time.monotonic() - self.ultima_actividad < 1.0):
                return
            try:
                actual = self.huella_persistencia()
            except Exception as exc:
                print(f'[NOT_VERIFIED] Consulta de persistencia: {exc}', flush=True)
                if forzar:
                    ultimo_total = total
                return
            ultimo_total = total
            resumen = self.resumen_huella(actual)
            self.resultado['observaciones_guardado'].append({'respuestas_y_fallos': total, 'persistencia': resumen})
            if primeras is None and self.secuencia_ok():
                primeras = actual
            print(f'[BD/API] Estado={resumen["estado"]}; folio={resumen["folio"]}; '
                  f'versión={resumen["version_informe"]}; documentos={resumen["documentos_por_clase"]}', flush=True)

        self.esperar_usuario(page, f'Pulsa {boton} directamente en Chromium. '
                            'No hay confirmaciones ni bloqueo de segundos clics. '
                            'Si pruebas otro guardado, espera primero la respuesta del sistema. '
                            'El frontend puede limpiar los archivos después de guardar; vuelve a seleccionarlos manualmente si necesitas repetir exactamente la carga.', observar)
        if self.en_curso:
            self.registrar('Guardado', 'BLOCKED', 'Se cerró el navegador con peticiones pendientes; revisar persistencia antes de repetir.')
        verificar()
        if self.en_curso:
            self.resultado['persistencia_verificada'] = False
        final = self.huella_persistencia()
        self.resultado['persistencia_final'] = self.resumen_huella(final)
        terminal = self.operaciones[-1]
        intentos = [x for x in self.resultado['peticiones'] if (x['metodo'], x['ruta']) == terminal]
        self.resultado['respuestas_operacion_principal'] = intentos
        if primeras is not None:
            antes, despues = self.resumen_huella(primeras), self.resumen_huella(final)
            self.resultado['comparacion_guardados'] = {'primer_guardado_observado': antes, 'final': despues,
                                                       'huella_sin_cambios': primeras == final}
            print(f'[DUPLICADOS] Respuestas de la operación principal: {[x["estado"] for x in intentos]}. '
                  f'Versión {antes["version_informe"]} → {despues["version_informe"]}; '
                  f'documentos {antes["documentos_por_clase"]} → {despues["documentos_por_clase"]}.', flush=True)
            print('[INFO] Un cambio de versión no demuestra duplicación. Revisar documentos, identificadores y reglas del sistema.', flush=True)
        if not page.is_closed():
            self.captura(page, 'despues')

    def cargar_archivos_visita(self, page, form, municipio, area):
        """Selecciona y verifica los archivos en el formulario original, sin guardar."""
        geo = [Path(p).resolve() for p in generar(municipio, area, self.carpeta)]
        componentes = {p.suffix.lower(): p for p in geo}
        extensiones = ('.shp', '.shx', '.dbf')
        if any(ext not in componentes for ext in extensiones):
            raise RuntimeError('El generador no produjo los tres componentes del shapefile.')
        shapes = [componentes[ext] for ext in extensiones]
        if len({p.stem for p in shapes}) != 1:
            raise RuntimeError('Los tres componentes del shapefile no tienen el mismo nombre base.')
        pdf = (self.carpeta / 'diagnostico_ficticio.pdf').resolve()
        pdf_ficticio(pdf)
        for archivo in [*shapes, pdf]:
            if not archivo.is_file() or archivo.stat().st_size <= 0:
                raise RuntimeError(f'Archivo de prueba ausente o vacío: {archivo}')
        with pdf.open('rb') as f:
            if f.read(5) != b'%PDF-':
                raise RuntimeError(f'El diagnóstico generado no es un PDF válido: {pdf}')
        self.resultado['archivos_generados_visita'] = [
            {'ruta': str(p), 'nombre': p.name, 'bytes': p.stat().st_size}
            for p in [*shapes, pdf]
        ]
        print('Archivos locales de visita:', flush=True)
        for archivo in [*shapes, pdf]:
            print(f'  {archivo}', flush=True)

        # El input oculto admite set_input_files; React recibe el evento change.
        shapefile = form.locator('input[type="file"][multiple]')
        evidencia = form.locator('input[type="file"][name="archivo"]')
        shapefile.wait_for(state='attached', timeout=15000)
        evidencia.wait_for(state='attached', timeout=15000)
        nombres = [p.name for p in shapes]
        boton = form.get_by_role('button', name='Subir .shp .shx .dbf', exact=True)
        grupo = boton.locator('..')
        from playwright.sync_api import expect
        estado = grupo.locator('span').filter(has_text=nombres[0])
        for intento in range(2):
            shapefile.set_input_files([str(p) for p in shapes])
            evidencia.set_input_files(str(pdf))
            # Verificar tanto el estado visible de React como el FileList nativo.
            expect(form.get_by_role('button', name='Guardar visita', exact=True)).to_be_enabled(timeout=15000)
            try:
                expect(estado).to_be_visible(timeout=3000)
                for nombre in nombres:
                    expect(estado).to_contain_text(nombre, timeout=3000)
            except AssertionError:
                print(f'[INFO] La UI no muestra los tres componentes ({intento + 1}/2).', flush=True)
                continue
            page.wait_for_timeout(350)
            archivos_shp = shapefile.evaluate('e => Array.from(e.files, f => ({nombre:f.name, bytes:f.size}))')
            archivos_pdf = evidencia.evaluate('e => Array.from(e.files, f => ({nombre:f.name, bytes:f.size}))')
            shp_ok = {f['nombre']: f['bytes'] for f in archivos_shp} == {p.name: p.stat().st_size for p in shapes}
            pdf_ok = archivos_pdf == [{'nombre': pdf.name, 'bytes': pdf.stat().st_size}]
            visible_ok = estado.count() == 1 and all(nombre in estado.inner_text() for nombre in nombres)
            if shp_ok and pdf_ok and visible_ok:
                self.resultado['archivos_seleccionados_visita'] = {'shapefile': archivos_shp, 'pdf': archivos_pdf}
                self.registrar('Archivos de visita', 'PASS', 'Los tres componentes del shapefile y el PDF están seleccionados y verificados en el formulario; aún no se han guardado.')
                return
            print(f'[INFO] La selección de archivos cambió durante la captura ({intento + 1}/2).', flush=True)
        raise RuntimeError('La interfaz no conservó los cuatro archivos. No se confirma la captura; revisar los archivos locales y la pantalla.')

    def visita(self, page, fila):
        if fila.get('estado') != 'recibida' or not fila.get('folio') or fila.get('dictamen_juridico'):
            raise RuntimeError('Visita requiere expediente recibido con folio y sin dictamen jurídico.')
        detalle = self.leer(f'/solicitudes/{self.ident}')
        previo = self.leer(f'/solicitudes/{self.ident}/informe-visita')
        if previo.get('informe') or previo.get('documentos') or (previo.get('superficie') or {}).get('comprobada') is not None or detalle.get('poligono_visita'):
            self.verificar_visita(nueva=False)
            if self.resultado.get('persistencia_verificada'):
                self.registrar('Visita existente', 'REUSED', 'Datos previos verificados; no se sobrescribirán.')
            else:
                self.registrar('Visita existente', 'BLOCKED', 'Persistencia previa parcial o inconsistente. La etapa 5 es solo consulta. No se sobrescribirá automáticamente; revisa el expediente y prueba la carga completa en etapa 4 con un escenario nuevo si procede.')
            self.conservar_vista(page, 'Ya hay datos de visita. Consulta la pantalla y el informe; no se realizará otra escritura.')
            return
        area = numero(detalle.get('superficie_ha', fila.get('superficie_ha')))
        if area is None or area <= 0:
            raise RuntimeError('No existe superficie geográfica positiva persistida; no se sustituirá por superficie declarada.')
        form = page.locator('form.validacion-forma')
        form.wait_for(timeout=15000)
        self.mediciones(form, detalle.get('datos_tecnicos') or fila.get('datos_tecnicos') or {}, area)
        self.llenar(form, 'Superficie comprobada (ha)', str(area))
        self.llenar(form, 'Observaciones técnicas', NOTA + ' No se realizó visita real.')
        self.resultado['superficie_objetivo_ha'] = area
        self.cargar_archivos_visita(page, form, fila['municipio'], area)
        self.resultado['campos'] = form.locator('input,select,textarea').evaluate_all('es => es.map(e => ({etiqueta:e.closest("label")?.innerText || e.name || e.type, valor:e.type === "file" ? Array.from(e.files).map(f => f.name) : e.value, marcado:e.type === "checkbox" ? e.checked : null}))')
        self.captura(page, 'visita_tecnica')
        self.registrar('Captura de visita', 'PASS', 'Mediciones sintéticas y los cuatro archivos seleccionados; todavía no persistidos.')
        print('Para aprobar la etapa 4, Guarda visita con el shapefile completo y el PDF seleccionados. Sin evidencia asociada, el resultado será FAIL aunque el sistema permita guardar.', flush=True)
        self.confirmar_ui(page, 'Guardar visita', VISITA, lambda: self.verificar_visita(nueva=True))

    def informe(self, page, fila):
        """Etapa 5: solo lectura, incluso si el expediente ya fue dictaminado."""
        if not fila.get('folio'):
            raise RuntimeError('La consulta de informe requiere expediente con folio de recepción.')
        self.activar_solo_lectura(page)
        inicial = self.huella_persistencia()
        self.resultado['persistencia_inicial'] = self.resumen_huella(inicial)
        self.resultado['validacion_archivos_etapa4'] = auditar_archivos_visita(
            {'poligono_visita': inicial.get('poligono_visita')}, inicial)
        self.resultado['modo_escritura'] = 'Etapa 5: solo lectura; ninguna carga ni modificación'
        page.goto(f'{BASE}/tramite/solicitudes/{self.ident}/informe-visita')
        page.get_by_role('heading', name='Informe de visita técnica').wait_for(timeout=15000)
        page.get_by_role('heading', name='Identificación', exact=True).wait_for(timeout=15000)
        self.captura(page, 'informe_consulta')
        print('[VALIDACIÓN ETAPA 4] ' + json.dumps(self.resultado['validacion_archivos_etapa4'], ensure_ascii=False), flush=True)
        self.esperar_usuario(page, 'Etapa 5: consulta exclusiva. No se seleccionan ni se suben archivos, no se modifica el informe. Si falta evidencia, se registra el fallo de la etapa 4.')
        self.verificar_visita(nueva=False)
        final = self.huella_persistencia()
        self.resultado['persistencia_final'] = self.resumen_huella(final)
        self.resultado['validacion_archivos_final'] = auditar_archivos_visita(
            {'poligono_visita': final.get('poligono_visita')}, final)
        sin_escrituras = not any(200 <= r['estado'] < 300 for r in self.resultado['peticiones'])
        sin_cambios = inicial == final
        self.resultado['consulta_sin_cambios'] = sin_cambios
        self.resultado['consulta_sin_escrituras'] = sin_escrituras
        self.registrar('Consulta sin modificaciones', 'PASS' if sin_escrituras and sin_cambios else 'FAIL',
                       'No se observaron escrituras exitosas ni cambios en los datos consultados.' if sin_escrituras and sin_cambios else 'Se observó una escritura exitosa o un cambio concurrente; revisar evidencia.')
        self.resultado['persistencia_verificada'] = bool(self.resultado['persistencia_verificada'] and sin_escrituras and sin_cambios and not self.en_curso)
        if not self.resultado['persistencia_verificada']:
            print('[FAIL] La visita no está completa o la consulta no fue estable. No avanzar; la documentación se carga exclusivamente en etapa 4.', flush=True)

    def verificar_visita(self, nueva=False):
        detalle = self.leer(f'/solicitudes/{self.ident}')
        r = self.leer(f'/solicitudes/{self.ident}/informe-visita')
        informe = r.get('informe') or {}
        sup = r.get('superficie') or {}
        docs = r.get('documentos') or []
        datos = informe.get('datos') or {}
        self.resultado.update(estado_final=detalle.get('estado'), folio=detalle.get('folio'), informe_visita=informe, superficie_visita=sup, documentos_visita=docs)
        if nueva:
            exitos = {(x['metodo'], x['ruta']) for x in self.resultado['peticiones_visita'] if 200 <= x['estado'] < 300}
            faltan = [list(k) for k in VISITA if k not in exitos]
            self.resultado['operaciones_etapa4_faltantes'] = faltan
            if faltan:
                self.registrar('Guardado etapa 4', 'NOT_VERIFIED', f'Operaciones sin respuesta exitosa: {faltan}. No se acredita la carga principal. La etapa 5 no permite recuperar archivos.')
        self.resultado['auditoria_archivos_visita'] = auditar_archivos_visita(detalle, r)
        asociado = set(informe.get('documentos') or [])
        a, b = numero(sup.get('comprobada')), numero(sup.get('geografica'))
        objetivo = self.resultado.get('superficie_objetivo_ha')
        area_ok = a is not None and b is not None and a > 0 and b > 0
        if nueva and area_ok:
            area_ok = abs(a - objetivo) <= .1 and abs(b - objetivo) <= .1
        checks = {'Superficie': area_ok, 'Polígono de visita': poligono_campo_valido(detalle),
                  'Informe': bool(informe.get('version') and informe.get('fecha_visita') and informe.get('tecnico')) and informe.get('estado') in ('borrador','finalizado'),
                  'Evidencia PDF de etapa 4 asociada': any(d.get('clase') == 'evidencia_visita' and d.get('id') in asociado for d in docs),
                  'Minuta': any(d.get('clase') == 'minuta_visita' for d in docs)}
        if nueva:
            checks['Cuatro operaciones de guardado etapa 4'] = not faltan
            checks['Mediciones simples'] = all(str(datos.get(k, '')) == v or (numero(v) is not None and numero(v) == numero(datos.get(k))) for k,v in self.esperado.items())
        if self.programa in ('CC', 'PSA'):
            tramos = datos.get('tramos')
            checks['Tramos'] = isinstance(tramos, list) and bool(tramos) and all(isinstance(t, dict) and t.get('concepto') for t in tramos)
            if self.programa == 'PSA' and nueva:
                checks['Cobertura PSA'] = isinstance(tramos,list) and any(isinstance(t,dict) and t.get('concepto') == 'templado' and numero(t.get('cobertura')) == 80 for t in tramos)
        if self.programa in ('PS','RHF'):
            dt = detalle.get('datos_tecnicos') or {}
            prefijo = 'mantenimiento' if self.programa == 'PS' else 'preservacion'
            conceptos = [f'{prefijo}_{y}' for y in (2023,2024,2025) if positivo(dt, f'{prefijo}_{y}')]
            if conceptos:
                tramos = datos.get('tramos') or []
                checks['Sobrevivencia por año'] = all(any(isinstance(t,dict) and t.get('concepto') == c and (numero(t.get('sobrevivencia')) == 85 if nueva else numero(t.get('sobrevivencia')) is not None) and (self.programa != 'RHF' or bool(t.get('zona'))) for t in tramos) for c in conceptos)
            if self.programa == 'RHF':
                poligonos = datos.get('poligonos') or []
                checks['Polígonos RHF'] = isinstance(poligonos,list) and bool(poligonos) and all((numero(v) or 0) > 0 for v in poligonos)
        for k, ok in checks.items():
            self.registrar(k, 'PASS' if ok else 'FAIL', 'Verificado mediante API' if ok else 'Dato ausente o diferente; revisar resultado.json')
        self.resultado['persistencia_verificada'] = all(checks.values())
        if not self.resultado['persistencia_verificada']:
            self.resultado['etapa4_incompleta'] = True

    def run(self):
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--programa', type=str.upper, choices=PROGRAMAS, default='CC')
        parser.add_argument('--correo', default='delegacion01@example.test')
        parser.add_argument('--id', type=int)
        parser.add_argument('--convocatoria-id', type=int)
        parser.add_argument('--etapa', choices=('auto','recepcion','visita','informe'), default='auto')
        parser.add_argument('--revision', choices=('simulada','correccion'), default='simulada')
        args = parser.parse_args()
        if any(v is not None and v <= 0 for v in (args.id,args.convocatoria_id)):
            parser.error('Los IDs deben ser positivos.')
        if args.programa != 'CC' and (args.id is None or args.convocatoria_id is None):
            parser.error('Indica --id y --convocatoria-id explícitamente.')
        if not args.correo.lower().endswith('@example.test'):
            parser.error('Solo cuentas ficticias @example.test.')
        self.programa, self.convocatoria_id = args.programa, args.convocatoria_id
        self.resultado.update(programa=self.programa, convocatoria_id=self.convocatoria_id)
        self.carpeta = ROOT / 'evidencias' / self.programa / 'delegaciones' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.carpeta.mkdir(parents=True, exist_ok=False)
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=False)
                page = browser.new_page(viewport={'width':1440,'height':1100})
                page.set_default_timeout(10000)
                try:
                    self.seguridad(page)
                    cuenta = self.login(page,args.correo)
                    fila = self.seleccionar(page,cuenta,args.id)
                    self.ident = fila['id']
                    self.token = page.evaluate("localStorage.getItem('fepi_tramite_token')")
                    if not self.token:
                        raise RuntimeError('No hay sesión para verificar persistencia.')
                    etapa = args.etapa if args.etapa != 'auto' else ('recepcion' if fila['estado'] == 'enviada' else 'visita')
                    self.resultado.update(solicitud_id=self.ident, convocatoria_id=fila.get('convocatoria_id'), estado_inicial=fila.get('estado'), estado_final=fila.get('estado'), delegacion=fila.get('delegacion'), etapa=etapa)
                    if self.programa == 'MFS' and etapa in ('visita','informe'):
                        self.registrar('Visita presencial', 'NO_APLICA', 'MFS se revisa en gabinete por Área Técnica según el flujo publicado; no se genera visita.')
                        self.resultado['no_aplica'] = True
                    elif etapa == 'informe':
                        self.informe(page, fila)
                    else:
                        page.goto(f'{BASE}/tramite/solicitudes/{self.ident}')
                        page.locator('.review-grid').first.wait_for(timeout=15000)
                        if etapa == 'recepcion':
                            self.recepcion(page,fila,args.revision)
                        else:
                            self.visita(page,fila)
                except Exception as exc:
                    print(f'[BLOCKED] {exc}', flush=True)
                    if not page.is_closed():
                        try:
                            self.captura(page,'error')
                        except Exception:
                            pass
                    if not page.is_closed():
                        self.conservar_vista(page, 'Ejecución interrumpida. La pantalla permanece disponible para diagnóstico.')
                    raise
                finally:
                    browser.close()
        except (Exception, KeyboardInterrupt) as exc:
            self.registrar('Ejecución', 'BLOCKED', str(exc) or type(exc).__name__)
        finally:
            contenido = json.dumps(self.resultado,ensure_ascii=False,indent=2)
            (self.carpeta/'resultado.json').write_text(contenido,encoding='utf-8')
            destino = os.environ.get(f'{self.programa}_FLUJO_DELEGACION_RESULTADO')
            if destino:
                Path(destino).write_text(contenido,encoding='utf-8')
            print(f'Evidencia: {self.carpeta}')
        if any(x['estado'] in ('BLOCKED','FAIL') for x in self.resultado['resultados']):
            raise SystemExit(1)
        if not self.resultado.get('no_aplica') and not self.resultado['persistencia_verificada']:
            raise SystemExit(1)


if __name__ == '__main__':
    DelegacionAutomation().run()
