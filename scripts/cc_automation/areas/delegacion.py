"""Recepción, visita e informe independientes; escrituras solo con confirmación humana."""

import argparse

import json

import logging

import os

import re
import time
import math

from datetime import date, datetime, timedelta

from pathlib import Path

from urllib.parse import urlparse

from urllib.request import Request, urlopen

from playwright.sync_api import Page, sync_playwright

from cc_automation.comun.credenciales import CredencialesLocales

from cc_automation.comun.geometria import generar

from cc_automation.comun.flujo import pdf_ficticio

from cc_automation.comun.modelos import BASE

ROOT = Path(__file__).resolve().parents[2]

from cc_automation.comun.registro_solicitante import api_get



LOG = logging.getLogger(__name__)



class DelegacionAutomation:
    """Prepara expedientes ficticios CC y PSA para revisión humana."""
    PETICIONES_VISITA = (
        ('POST', 'informe-visita/shapefile'),
        ('PUT', 'validacion-superficie'),
        ('POST', 'validacion-superficie/evidencia'),
        ('PUT', 'informe-visita'),
    )
    def __init__(self) -> None:
        self.programa = 'CC'
        self.convocatoria_id = None
        self.resultado: dict = {'resultados': [], 'errores_http': [], 'capturas': [], 'estado_final': 'NOT_VERIFIED'}
        self.carpeta: Path = ROOT / 'evidencias' / self.programa / 'delegaciones' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.control = {'solicitud_id': None, 'permitir': None, 'terminar': False, 'visita_pendientes': [], 'visita_en_curso': False, 'visita_autorizada': False, 'visita_inicio': None}
        self.resultado['peticiones_visita'] = []


    def registrar(self, etapa: str, estado: str, detalle: str) -> None:
        self.resultado['resultados'].append({'etapa': etapa, 'estado': estado, 'detalle': detalle})
        print(f'[{estado}] {etapa}: {detalle}', flush=True)


    def seguridad(self, page: Page) -> None:
        def route(r):
            req = r.request
            url = urlparse(req.url)
            if url.scheme not in ('http', 'https') or url.hostname not in ('localhost', '127.0.0.1', '::1'):
                return r.abort()
            if req.method not in ('GET', 'HEAD', 'OPTIONS'):
                sesion = req.method == 'POST' and url.path.endswith('/sesion')
                prefijo = f"/api/tramite/v1/solicitudes/{self.control['solicitud_id']}/"
                consulta = req.method == 'POST' and url.path == prefijo + 'validacion-superficie/calcular'
                pendientes = self.control['visita_pendientes']
                visita_aprobada = bool(pendientes and (req.method, url.path) == (pendientes[0][0], prefijo + pendientes[0][1]))
                if visita_aprobada:
                    pendientes.pop(0)
                permiso = self.control['permitir']
                ruta_aprobada = (permiso and req.method in ('POST', 'PUT') and
                                 url.path == f"/api/tramite/v1/solicitudes/{self.control['solicitud_id']}/{permiso}")
                if ruta_aprobada:
                    self.control['permitir'] = None
                if not (sesion or consulta or ruta_aprobada or visita_aprobada):
                    return r.fulfill(status=403, content_type='application/json', body=json.dumps({'detail': 'Acción bloqueada: confirma la operación de esta etapa.'}))
            return r.continue_()
        page.route('**/*', route)
        def respuesta(r):
            ruta = urlparse(r.url).path
            if r.status >= 400:
                error = {'estado': r.status, 'url': r.url.split('?')[0], 'metodo': r.request.method}
                if not ruta.endswith('/sesion'):
                    try: error['detalle'] = r.json()
                    except Exception: pass
                self.resultado['errores_http'].append(error)
            prefijo = f"/api/tramite/v1/solicitudes/{self.control['solicitud_id']}/"
            if self.control['visita_en_curso'] and ruta.startswith(prefijo) and (r.request.method, ruta[len(prefijo):]) in self.PETICIONES_VISITA:
                self.resultado['peticiones_visita'].append({'metodo': r.request.method, 'ruta': ruta[len(prefijo):], 'estado': r.status})
                if not r.ok or ruta == prefijo + 'informe-visita':
                    self.control['visita_pendientes'] = []
                    self.control['visita_en_curso'] = False
        page.on('response', respuesta)


    def captura(self, page: Page, nombre: str) -> None:
        path = self.carpeta / f'{nombre}.png'
        page.screenshot(path=str(path), full_page=True)
        self.resultado['capturas'].append(str(path))


    def login(self, page: Page, correo: str) -> dict:
        page.goto(BASE + '/tramite')
        page.get_by_role('heading', name='Soy personal', exact=True).click()
        page.locator('input[name="correo"]').fill(correo)
        page.locator('input[name="password"]').fill(CredencialesLocales.password())
        with page.expect_response(lambda r: r.request.method == 'POST' and urlparse(r.url).path.endswith('/sesion')) as pendiente:
            page.get_by_role('button', name='Entrar', exact=True).click()
        respuesta = pendiente.value
        if not respuesta.ok:
            raise RuntimeError(f'Inicio de sesión fallido: HTTP {respuesta.status}')
        cuenta = respuesta.json()
        if cuenta.get('puesto') != 'delegacion':
            raise RuntimeError('La cuenta no corresponde a Delegación Regional.')
        page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")
        return cuenta


    def seleccionar(self, page: Page, cuenta: dict, identificador: int | None) -> dict:
        filas = api_get(page, '/solicitudes')
        if not cuenta.get('delegacion'):
            raise RuntimeError('La cuenta no tiene delegación asignada.')
        claves = ('ficticio', 'ficticia', f'{self.programa.lower()}-test', 'demo-predio', 'predio de prueba')
        filas = [f for f in filas
                 if f.get('programa') == self.programa
                 and f.get('delegacion') == cuenta['delegacion']
                 and f.get('estado') in ('enviada', 'recibida')
                 and any(k in str(f.get('nombre_predio', '')).casefold() for k in claves)]
        if self.convocatoria_id is not None:
            filas = [f for f in filas if f.get('convocatoria_id') == self.convocatoria_id]
        if self.programa == 'PSA':
            filas = [f for f in filas if re.fullmatch(r'PREDIO FICTICIO PSA-TEST-0[1-5]', str(f.get('nombre_predio', '')).strip(), re.I)]
        if identificador is not None:
            filas = [f for f in filas if f.get('id') == identificador]
        if not filas:
            raise RuntimeError(f'No existe un expediente {self.programa} ficticio enviado o recibido compatible con esta delegación, convocatoria e ID.')
        filas.sort(key=lambda f: (f['estado'] != 'enviada', f['id']))
        return filas[0]
    def recepcion(self, page: Page, fila: dict, revision: str) -> None:
        detalle = api_get(page, f"/solicitudes/{fila['id']}")
        if detalle.get('revision_delegacion'):
            self.registrar('Revisión previa', 'BLOCKED', 'El expediente tiene marcas de Delegación existentes; no se sobrescriben automáticamente.')
            return
        predio = page.get_by_role('button', name='Predio correcto', exact=True)
        if predio.count() != 1:
            raise RuntimeError('No se encontró la marca de revisión del predio.')
        predio.click()
        revisados = []
        for row in page.locator('li.doc-fila').all():
            boton = row.get_by_role('button', name='No aprobado' if revision == 'correccion' else 'Aprobado', exact=True)
            if boton.count():
                boton.click()
                if revision == 'correccion':
                    row.locator('textarea').fill('PRUEBA DE SOFTWARE: archivo ficticio sin validez oficial; verificar el requisito.')
                revisados.append(row.inner_text())
        if not revisados:
            raise RuntimeError('No se encontraron documentos revisables en la recepción.')
        formulario = page.locator('form.bloque').filter(has=page.get_by_role('heading', name='Comprobante', exact=True))
        operacion = date.fromisoformat(api_get(page, '/fecha-operacion')['valor'])
        fecha = (operacion + timedelta(days=7)).isoformat()
        formulario.locator('input[type=date]').fill(fecha)
        formulario.locator('textarea').fill('PRUEBA DE SOFTWARE: revisión simulada con archivos ficticios; sin visita realizada ni validación oficial.')
        correccion = page.locator('form.bloque').filter(has=page.get_by_role('heading', name='Pedir corrección', exact=True))
        if correccion.count(): correccion.locator('textarea').fill('PRUEBA DE SOFTWARE: documentación ficticia sin validez oficial; subsanación simulada.')
        self.resultado.update({'revision_simulada': revision, 'fecha_visita_capturada': fecha, 'documentos_revisados': revisados})
        self.captura(page, 'recepcion')
        self.registrar('Recepción documental', 'PASS', f'Predio, {len(revisados)} documentos, fecha y observaciones capturados para prueba; la validez no se verifica.')


    def revisar_recepcion(self, page: Page, fila: dict) -> None:
        token = page.evaluate("localStorage.getItem('fepi_tramite_token')")
        if not token:
            raise RuntimeError('No se puede verificar la recepción sin sesión.')


        def autorizar(source, accion):
            rutas = {'comprobante': 'comprobante', 'correccion': 'correccion', 'borrador': 'revision-documental/borrador'}
            if accion in rutas:
                self.control['permitir'] = rutas[accion]
            elif accion == 'terminar':
                self.control['terminar'] = True
            return True


        page.expose_binding('cc_delegacion_accion', autorizar)
        page.evaluate(r'''() => {
          let reentrada = false;
          function confirmar(titulo, continuar) {
            const fondo = document.createElement('div');
            fondo.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:2147483647;display:grid;place-items:center';
            const caja = document.createElement('div');
            caja.style.cssText = 'background:white;color:#173b2c;padding:24px;border-radius:8px;max-width:460px;font:16px sans-serif';
            const encabezado = document.createElement('h2'); encabezado.textContent = titulo;
            const mensaje = document.createElement('p'); mensaje.textContent = '¿Autorizas esta acción sobre el expediente ficticio de prueba?';
            const cancelar = document.createElement('button'); cancelar.type = 'button'; cancelar.textContent = 'Cancelar';
            const aceptar = document.createElement('button'); aceptar.type = 'button'; aceptar.textContent = 'Confirmar';
            cancelar.style.cssText = aceptar.style.cssText = 'margin:10px;padding:10px';
            cancelar.onclick = () => fondo.remove();
            aceptar.onclick = async () => { fondo.remove(); await continuar(); };
            caja.append(encabezado,mensaje,cancelar,aceptar); fondo.append(caja); document.body.append(fondo);
          }
          document.addEventListener('click', e => {
            const boton = e.target.closest('button');
            if (!boton || reentrada) return;
            const acciones = {'Guardar comprobante':'comprobante', 'Pedir corrección':'correccion', 'Guardar borrador de revisión':'borrador'};
            const accion = acciones[boton.textContent.trim()];
            if (!accion) return;
            e.preventDefault(); e.stopImmediatePropagation();
            confirmar(boton.textContent.trim(), async () => {
              await window.cc_delegacion_accion(accion);
              reentrada = true; boton.click(); reentrada = false;
            });
          }, true);
          const terminar = document.createElement('button');
          terminar.type = 'button'; terminar.textContent = 'Terminar revisión';
          terminar.style.cssText = 'position:fixed;right:20px;bottom:20px;z-index:2147483646;padding:12px;background:#214f3d;color:white;border:0;border-radius:6px;cursor:pointer';
          terminar.onclick = () => window.cc_delegacion_accion('terminar');
          document.body.append(terminar);
        }''')
        print('Revisa la recepción en Chromium. La aprobación es simulada y no acredita documentos oficiales.', flush=True)
        print('Puedes confirmar la acción elegida en pantalla o terminar sin guardar.', flush=True)
        while not self.control['terminar'] and not page.is_closed():
            try: page.wait_for_timeout(250)
            except Exception:
                if not page.is_closed(): raise
        self.control['permitir'] = None
        try:
            req = Request(f"{BASE}/api/tramite/v1/solicitudes/{fila['id']}", headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'})
            with urlopen(req, timeout=15) as response:
                actual = json.load(response)
            self.resultado.update({'estado_final': actual.get('estado'), 'folio': actual.get('folio'), 'persistencia_verificada': False})
            if self.resultado.get('revision_simulada') == 'correccion' and actual.get('estado') == 'subsanacion':
                self.resultado['persistencia_verificada'] = True
                self.registrar('Subsanación', 'PASS', 'Devolución para corrección verificada por API.')
            elif self.resultado.get('revision_simulada') != 'correccion' and actual.get('estado') == 'recibida' and actual.get('folio'):
                self.resultado['persistencia_verificada'] = True
                self.registrar('Comprobante', 'PASS', f"Recepción verificada; folio {actual['folio']}.")
            else:
                self.registrar('Comprobante', 'NOT_VERIFIED', f"Estado observado: {actual.get('estado')}; acción esperada no confirmada.")
        except Exception as exc:
            self.registrar('Verificación de recepción', 'NOT_VERIFIED', str(exc))


    def visita(self, page: Page, fila: dict) -> None:
        form = page.locator('form.validacion-forma')
        form.wait_for(timeout=10000)
        if self.programa == 'PSA':
            self.mediciones_psa(form)
            superficie = str(fila.get('superficie_ha') or '')
            if not superficie or float(superficie) <= 0:
                raise RuntimeError('PSA no tiene superficie geográfica positiva persistida. No se sustituirá por superficie declarada.')
        else:
            for seccion in form.locator('section.tramo').all():
                for nombre in ('Templada', 'Semiárida', 'Bosque tropical caducifolio'):
                    seccion.get_by_label(nombre, exact=True).check()
                for zona in seccion.locator('.tramo-zona').all():
                    for etiqueta, valor in [('Densidad (%)', '70'), ('Edad (años)', '5'), ('Cobertura de bosque natural (%)', '10')]:
                        control = zona.get_by_label(etiqueta, exact=True)
                        control.fill(valor)
                        if control.input_value() != valor:
                            raise RuntimeError(f'No se conservó {etiqueta} en una zona de prueba.')
            for etiqueta in ('Incendio esta temporada o la anterior', 'Otro pago por captura de carbono'):
                form.locator('label').filter(has_text=re.compile('^' + re.escape(etiqueta))).locator('select').select_option('no')
            superficie = str(fila.get('superficie_ha') or (fila.get('datos_tecnicos') or {}).get('superficie_total') or '2')
        form.get_by_label('Superficie comprobada (ha)', exact=True).fill(superficie)
        form.get_by_label('Observaciones técnicas', exact=True).fill('PRUEBA DE SOFTWARE: mediciones sintéticas; no se realizó una visita de campo.')
        try:
            geometria = generar(fila['municipio'], float(superficie), self.carpeta)
            form.locator('input[type=file][multiple]').set_input_files([str(p) for p in geometria[:3]])
            self.registrar('Polígono', 'PASS', 'Shapefile ficticio seleccionado; no representa un predio real.')
        except (ValueError, KeyError) as exc:
            self.registrar('Polígono', 'BLOCKED', str(exc))
            return
        pdf = self.carpeta / 'diagnostico_ficticio.pdf'
        pdf_ficticio(pdf)
        form.locator('input[name=archivo]').set_input_files(str(pdf))
        self.captura(page, 'visita_tecnica')
        self.resultado['campos'] = form.locator('input, select, textarea').evaluate_all('es => es.map(e => ({etiqueta:e.closest("label")?.innerText || e.name || e.type, valor:e.type === "file" ? Array.from(e.files).map(f => f.name) : e.value, marcado:e.type === "checkbox" ? e.checked : null}))')
        self.registrar('Visita técnica', 'PASS', 'Mediciones y archivos de prueba seleccionados en pantalla; sin persistir.')
        self.resultado['superficie_objetivo_ha'] = float(superficie)


    @staticmethod
    def seleccionar_opcion(scope, etiqueta: str, valor: str) -> None:
        # El label contiene también los textos de las opciones del select.
        control = scope.locator('label').filter(
            has_text=re.compile(r'^\s*' + re.escape(etiqueta))
        ).locator('select')
        control.wait_for(state='visible', timeout=10000)
        control.select_option(value=valor)
        if control.input_value() != valor:
            raise RuntimeError(f'No se conservó {etiqueta}: {valor}.')

    def mediciones_psa(self, form) -> None:
        # Valores sintéticos del escenario, no observaciones de campo.
        for nombre in ('Bosque templado', 'Bosque tropical caducifolio', 'Vegetación semiárida'):
            control = form.get_by_label(nombre, exact=True)
            if nombre == 'Bosque templado':
                control.check()
            elif control.is_checked():
                control.uncheck()
        valores = {
            'Cobertura arbolada (%)': '80',
            'Superficie en cuenca alta (%)': '60',
            'Superficie en cuenca media o baja (%)': '40',
        }
        for etiqueta, valor in valores.items():
            control = form.get_by_label(etiqueta, exact=True)
            control.fill(valor)
            if control.input_value() != valor:
                raise RuntimeError(f'No se conservó {etiqueta}.')
        opciones = {
            'Tala clandestina': 'no',
            'Plagas o enfermedades': 'no',
            'Incendio esta temporada o la anterior': 'no',
            'Cambio de uso de suelo forestal': 'no',
            'Corriente o cuerpo de agua': 'permanente',
        }
        for etiqueta, valor in opciones.items():
            self.seleccionar_opcion(form, etiqueta, valor)
        self.resultado['mediciones_psa_sinteticas'] = {'formacion': 'Bosque templado', **valores, **opciones}
    def consultar_visita(self, token: str, identificador: int) -> tuple[dict, dict]:
        def leer(ruta):
            req = Request(f"{BASE}/api/tramite/v1/solicitudes/{identificador}{ruta}", headers={'Authorization': f'Bearer {token}', 'Accept': 'application/json'})
            with urlopen(req, timeout=15) as response:
                return json.load(response)
        return leer(''), leer('/informe-visita')

    def verificar_visita(self, detalle: dict, respuesta: dict, nueva: bool = False) -> bool:
        informe = respuesta.get('informe') or {}
        superficie = respuesta.get('superficie') or {}
        datos = informe.get('datos') or {}
        documentos = respuesta.get('documentos') or []
        asociados = set(informe.get('documentos') or [])
        evidencias = [d for d in documentos if d.get('clase') == 'evidencia_visita' and d.get('id') in asociados]
        minutas = [d for d in documentos if d.get('clase') == 'minuta_visita']
        self.resultado.update({'estado_final': detalle.get('estado'), 'folio': detalle.get('folio'), 'informe_visita': informe, 'superficie_visita': superficie, 'documentos_visita': documentos})
        def comprobar(etapa, ok, mensaje):
            self.registrar(etapa, 'PASS' if ok else 'FAIL', mensaje)
            return bool(ok)
        def numero(valor):
            try:
                n = float(valor)
                return n if math.isfinite(n) else None
            except (ValueError, TypeError): return None
        comprobada = numero(superficie.get('comprobada'))
        geografica = numero(superficie.get('geografica'))
        objetivo = self.resultado.get('superficie_objetivo_ha')
        area_ok = comprobada is not None and comprobada > 0 and geografica is not None and geografica > 0
        if nueva and area_ok and objetivo is not None:
            area_ok = abs(comprobada - objetivo) <= 0.1 and abs(geografica - objetivo) <= 0.1
        checks = [
            comprobar('Superficie de visita', area_ok, f'Comprobada={comprobada}; geográfica={geografica} ha.'),
            comprobar('Polígono', bool(detalle.get('poligono_visita')) and geografica is not None and geografica > 0, 'Polígono de campo diferenciado del polígono del solicitante.'),
            comprobar('Informe persistido', bool(informe.get('version')) and informe.get('estado') in ('borrador', 'finalizado') and bool(informe.get('fecha_visita')) and bool(informe.get('tecnico')), f"Versión={informe.get('version')}; estado={informe.get('estado')}."),
            comprobar('Evidencia asociada', bool(evidencias), f'{len(evidencias)} PDF de evidencia asociados al informe.'),
            comprobar('Minuta', bool(minutas), f'{len(minutas)} minutas registradas por API.'),
        ]
        if self.programa == 'PSA':
            esperado = {'cuenca_alta': '60', 'cuenca_media': '40', 'tala': 'no', 'plagas': 'no', 'incendio': 'no', 'cambio_suelo': 'no', 'clase_agua': 'permanente'}
            if nueva:
                faltantes = [k for k,v in esperado.items() if str(datos.get(k, '')) != v]
                tramos = datos.get('tramos')
                tramos_ok = isinstance(tramos, list) and any(isinstance(t, dict) and t.get('concepto') == 'templado' and numero(t.get('cobertura')) == 80 for t in tramos)
            else:
                faltantes = [k for k in esperado if datos.get(k) in (None, '')]
                tramos = datos.get('tramos')
                tramos_ok = isinstance(tramos, list) and bool(tramos) and all(isinstance(t, dict) and t.get('concepto') and numero(t.get('cobertura')) is not None for t in tramos)
            checks.append(comprobar('Mediciones PSA', not faltantes and tramos_ok, f'Campos faltantes o distintos: {faltantes}; formación y cobertura: {tramos_ok}.'))
        if nueva:
            recibidas = [(r['metodo'],r['ruta']) for r in self.resultado['peticiones_visita'] if 200 <= r['estado'] < 300]
            checks.append(comprobar('Secuencia de persistencia', recibidas == list(self.PETICIONES_VISITA), f'Respuestas exitosas: {recibidas}.'))
        ok = all(checks) and not any(r['estado'] in ('FAIL','BLOCKED') for r in self.resultado['resultados'])
        self.resultado['persistencia_verificada'] = ok
        return ok

    def revisar_visita(self, page: Page, fila: dict) -> None:
        token = page.evaluate("localStorage.getItem('fepi_tramite_token')")
        if not token: raise RuntimeError('No hay sesión para verificar la visita.')
        def autorizar(source, accion):
            if accion == 'guardar':
                if self.control['visita_autorizada'] or self.control['terminar']:
                    return False
                self.control['visita_autorizada'] = True
                self.control['visita_en_curso'] = True
                self.control['visita_inicio'] = time.monotonic()
                self.control['visita_pendientes'] = list(self.PETICIONES_VISITA)
                return True
            if accion == 'terminar':
                if self.control['visita_en_curso']: return False
                self.control['terminar'] = True
                return True
            return False
        page.expose_binding('cc_visita_accion', autorizar)
        page.evaluate(r'''() => {
          let reentrada = false;
          const form = document.querySelector('form.validacion-forma');
          if (!form) throw new Error('No se encontró el formulario de visita');
          document.addEventListener('click', e => {
            const boton = e.target.closest('button');
            if (!boton || reentrada || !form.contains(boton) || boton.textContent.trim() !== 'Guardar visita') return;
            e.preventDefault(); e.stopImmediatePropagation();
            if (document.getElementById('confirmar-visita-prueba')) return;
            const fondo = document.createElement('div'); fondo.id = 'confirmar-visita-prueba';
            fondo.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:2147483647;display:grid;place-items:center';
            const caja = document.createElement('div'); caja.style.cssText = 'background:white;color:#173b2c;padding:24px;border-radius:8px;max-width:460px;font:16px sans-serif';
            const texto = document.createElement('p'); texto.textContent = '¿Confirmas guardar las mediciones y archivos sintéticos de este expediente de prueba?';
            const cancelar = document.createElement('button'); cancelar.type='button'; cancelar.textContent='Cancelar'; cancelar.onclick=()=>fondo.remove();
            const confirmar = document.createElement('button'); confirmar.type='button'; confirmar.textContent='Confirmar guardado';
            confirmar.onclick=async()=>{ confirmar.disabled=true; const ok=await window.cc_visita_accion('guardar'); fondo.remove(); if(ok){reentrada=true;boton.click();reentrada=false;} };
            caja.append(texto,cancelar,confirmar); fondo.append(caja); document.body.append(fondo);
          },true);
          const terminar=document.createElement('button'); terminar.type='button'; terminar.textContent='Terminar visita';
          terminar.style.cssText='position:fixed;right:20px;bottom:20px;z-index:2147483646;padding:12px;background:#214f3d;color:white;border:0;border-radius:6px;cursor:pointer';
          terminar.onclick=async()=>{ if(!(await window.cc_visita_accion('terminar'))) terminar.textContent='Guardado en curso; vuelve a pulsar al terminar'; };
          document.body.append(terminar);
        }''')
        print('Revisa la visita, pulsa Guardar visita y confirma. Espera la respuesta de la interfaz y pulsa Terminar visita.', flush=True)
        while not self.control['terminar'] and not page.is_closed():
            if self.control['visita_en_curso'] and time.monotonic() - self.control['visita_inicio'] > 90:
                self.control['visita_pendientes'] = []
                self.control['visita_en_curso'] = False
                self.registrar('Guardado de visita', 'FAIL', 'La secuencia no terminó; comprueba la interfaz y termina la visita para consultar la persistencia parcial.')
            try: page.wait_for_timeout(250)
            except Exception:
                if not page.is_closed(): raise
        self.control['visita_pendientes'] = []
        detalle, respuesta = self.consultar_visita(token, fila['id'])
        if not page.is_closed(): self.captura(page, 'visita_despues')
        if not self.control['visita_autorizada']:
            self.registrar('Guardado de visita', 'NOT_VERIFIED', 'El usuario no autorizó el guardado.')
            return
        self.verificar_visita(detalle, respuesta, nueva=True)

    def informe(self, page: Page, fila: dict) -> None:
        token = page.evaluate("localStorage.getItem('fepi_tramite_token')")
        detalle, respuesta = self.consultar_visita(token, fila['id'])
        self.verificar_visita(detalle, respuesta)
        page.goto(f"{BASE}/tramite/solicitudes/{fila['id']}/informe-visita")
        page.get_by_role('heading', name='Informe de visita técnica').wait_for(timeout=15000)
        page.get_by_role('heading', name='Identificación', exact=True).wait_for(timeout=15000)
        self.captura(page, 'informe_visita')
        print('Consulta del informe persistido. Las escrituras están bloqueadas; no se vuelven a cargar archivos.')
        input('Presiona Enter para cerrar el informe: ')

    def run(self) -> None:
        logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--correo', default='delegacion01@example.test')
        parser.add_argument('--id', type=int, help='ID del expediente ficticio')
        parser.add_argument('--programa', type=str.upper, choices=('CC', 'PSA'), default='CC')
        parser.add_argument('--convocatoria-id', type=int)
        parser.add_argument('--etapa', choices=('auto', 'recepcion', 'visita', 'informe'), default='auto')
        parser.add_argument('--revision', choices=('simulada', 'correccion'), default='simulada', help='Marcas para la recepción de prueba')
        args = parser.parse_args()
        if args.id is not None and args.id <= 0:
            parser.error('--id debe ser positivo')
        if args.convocatoria_id is not None and args.convocatoria_id <= 0:
            parser.error('--convocatoria-id debe ser positivo')
        if args.programa == 'PSA' and (args.id is None or args.convocatoria_id is None):
            parser.error('PSA requiere --id y --convocatoria-id para no elegir expedientes accidentalmente.')
        self.programa = args.programa
        self.convocatoria_id = args.convocatoria_id
        self.resultado.update({'programa': self.programa, 'convocatoria_id': self.convocatoria_id, 'persistencia_verificada': False})
        self.carpeta = ROOT / 'evidencias' / self.programa / 'delegaciones' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        if not args.correo.lower().endswith('@example.test'):
            raise SystemExit('Solo se permiten cuentas de prueba @example.test.')
        self.carpeta.mkdir(parents=True)
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=False)
                try:
                    context = browser.new_context(viewport={'width': 1440, 'height': 1100})
                    page = context.new_page()
                    page.set_default_timeout(5000)
                    self.seguridad(page)
                    cuenta = self.login(page, args.correo)
                    fila = self.seleccionar(page, cuenta, args.id)
                    self.resultado.update({'solicitud_id': fila['id'], 'estado_inicial': fila['estado'], 'delegacion': fila['delegacion'], 'convocatoria_id': fila.get('convocatoria_id')})
                    if args.etapa == 'recepcion' and fila['estado'] != 'enviada':
                        raise RuntimeError('La recepción exige una solicitud enviada; no se repetirá una recepción existente.')
                    if args.etapa in ('visita', 'informe') and fila['estado'] != 'recibida':
                        raise RuntimeError('La visita exige una solicitud recibida con folio.')
                    self.control['solicitud_id'] = fila['id']
                    etapa = args.etapa if args.etapa != 'auto' else ('recepcion' if fila['estado'] == 'enviada' else 'visita')
                    self.resultado['etapa'] = etapa
                    if etapa == 'informe':
                        self.informe(page, fila)
                    else:
                        page.goto(f"{BASE}/tramite/solicitudes/{fila['id']}")
                        page.locator('.review-grid').first.wait_for(timeout=15000)
                        if fila['estado'] == 'enviada':
                            self.recepcion(page, fila, args.revision)
                            if not any(x['estado'] == 'BLOCKED' for x in self.resultado['resultados']):
                                self.revisar_recepcion(page, fila)
                        else:
                            if not fila.get('folio'):
                                raise RuntimeError('El expediente recibido no tiene folio.')
                            self.resultado['estado_final'] = fila['estado']
                            token = page.evaluate("localStorage.getItem('fepi_tramite_token')")
                            detalle, previo = self.consultar_visita(token, fila['id'])
                            if previo.get('informe') or previo.get('documentos') or (previo.get('superficie') or {}).get('comprobada') is not None or detalle.get('poligono_visita'):
                                raise RuntimeError('Ya hay datos de visita persistidos (completos o parciales). Ejecuta --etapa informe para revisar; no se sobrescribirán.')
                            self.visita(page, fila)
                            if not any(x['estado'] in ('BLOCKED','FAIL') for x in self.resultado['resultados']):
                                self.revisar_visita(page, fila)
                except Exception:
                    try:
                        self.captura(page, 'error')
                        (self.carpeta / 'pantalla.txt').write_text(page.locator('body').inner_text(), encoding='utf-8')
                    except Exception:
                        pass
                    raise
                finally: browser.close()
        except Exception as exc:
            LOG.error('Ejecución bloqueada: %s', exc)
            self.registrar('Ejecución', 'BLOCKED', str(exc))
        finally:
            (self.carpeta / 'resultado.json').write_text(json.dumps(self.resultado, ensure_ascii=False, indent=2), encoding='utf-8')
            destino_flujo = os.environ.get(f'{self.programa}_FLUJO_DELEGACION_RESULTADO')
            if destino_flujo:
                Path(destino_flujo).write_text(json.dumps(self.resultado, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f'Evidencia: {self.carpeta}')
        if self.resultado.get('etapa') in ('recepcion', 'visita', 'informe') and not self.resultado.get('persistencia_verificada'):
            raise SystemExit(1)
        if any(r['estado'] in ('FAIL', 'BLOCKED') for r in self.resultado['resultados']):
            raise SystemExit(1)


if __name__ == "__main__":
    DelegacionAutomation().run()
