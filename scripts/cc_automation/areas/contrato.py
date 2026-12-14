"""Carga de adhesión desde Área Técnica para expedientes ficticios de los cinco programas."""
import argparse
import json
import os
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse
from playwright.sync_api import sync_playwright
from cc_automation.areas.delegacion import DelegacionAutomation
from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.comun.flujo import pdf_ficticio
from cc_automation.comun.modelos import BASE, ROOT
from cc_automation.comun.registro_solicitante import api_get
from cc_automation.orquestador import FlujoIntegral

PROGRAMAS = ('CC', 'PSA', 'RHF', 'PS', 'MFS')

class ContratoAutomation:
    def __init__(self):
        self.programa = 'CC'
        self.evidencia = DelegacionAutomation()
        self.ident = None
        self.autorizar = False
        self.terminar = False

    def ficticia(self, fila):
        return fila.get('programa') == self.programa and bool(re.fullmatch(
            rf'PREDIO FICTICIO {self.programa}-TEST-\d{{2}}', str(fila.get('nombre_predio') or '').strip(), re.I))

    def seleccionar(self, filas, ident, convocatoria=None):
        candidatas = [f for f in filas if self.ficticia(f) and (ident is None or f.get('id') == ident)
                     and (convocatoria is None or f.get('convocatoria_id') == convocatoria)]
        if len(candidatas) != 1:
            raise RuntimeError('Se requiere un expediente ficticio único del programa y convocatoria seleccionados.')
        fila = candidatas[0]
        if sum(f.get('convocatoria_id') == fila.get('convocatoria_id') and str(f.get('nombre_predio','')).strip().casefold() == str(fila['nombre_predio']).strip().casefold() for f in filas) != 1:
            raise RuntimeError('Escenario duplicado; no se modificará.')
        if fila.get('estado') not in ('resuelta', 'formalizada'):
            raise RuntimeError('Se requiere expediente resuelto o formalizado. La API de adhesión verificará la aprobación.')
        return fila

    def expediente_local(self, ident, convocatoria):
        runner = FlujoIntegral()
        runner.programa = self.programa
        return self.seleccionar(runner.filas(), ident, convocatoria)

    def validar_detalle(self, fila, seleccionada):
        if not self.ficticia(fila) or fila.get('id') != seleccionada['id'] or fila.get('nombre_predio') != seleccionada.get('nombre_predio') or fila.get('folio') != seleccionada.get('folio'):
            raise RuntimeError('La adhesión no coincide con el expediente seleccionado.')
        if fila.get('adhesion') not in ('pendiente', 'en_expediente', 'falta_proyecto'):
            raise RuntimeError('Estado de adhesión desconocido.')
        piezas = fila.get('piezas') or []
        claves = [p.get('clave') for p in piezas]
        if 'archivo' not in claves or len(claves) != len(set(claves)) or not set(claves) <= {'archivo', 'metas', 'asesor', 'documento_bancario'}:
            raise RuntimeError('La API devolvió piezas de adhesión inesperadas.')
        return piezas

    def seguridad(self, page):
        base = urlparse(BASE)
        if base.scheme != 'http' or base.hostname not in ('localhost','127.0.0.1','::1'):
            raise RuntimeError('Solo se permite la instancia local HTTP.')
        def ruta(route):
            req = route.request
            u = urlparse(req.url)
            if (u.scheme,u.netloc) != (base.scheme,base.netloc):
                return route.abort()
            if req.method not in ('GET','HEAD','OPTIONS'):
                login = req.method == 'POST' and u.path == '/api/tramite/v1/sesion'
                guardar = req.method == 'POST' and self.autorizar and u.path == f'/api/tramite/v1/tecnica/adhesion/{self.ident}'
                if guardar:
                    self.autorizar = False
                if not (login or guardar):
                    return route.fulfill(status=403, content_type='application/json', body='{"detail":"Operación no autorizada"}')
            return route.continue_()
        page.route('**/*', ruta)
        page.on('response', lambda r: self.evidencia.resultado['errores_http'].append({'estado':r.status,'url':urlparse(r.url).path}) if r.status >= 400 else None)

    def login(self, page, correo):
        page.goto(BASE+'/tramite')
        page.get_by_role('heading',name='Soy personal',exact=True).click()
        page.locator('input[name=correo]').fill(correo)
        page.locator('input[name=password]').fill(CredencialesLocales.password())
        with page.expect_response(lambda r:r.request.method=='POST' and urlparse(r.url).path=='/api/tramite/v1/sesion') as pending:
            page.get_by_role('button',name='Entrar',exact=True).click()
        if not pending.value.ok or pending.value.json().get('puesto')!='area_tecnica':
            raise RuntimeError('No se confirmó el rol Área Técnica.')
        page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")

    def revisar(self, page):
        def accion(source, valor):
            if valor=='guardar': self.autorizar=True
            elif valor=='terminar': self.terminar=True
            return True
        page.expose_binding('contrato_accion_prueba', accion)
        page.evaluate('''() => {
          let reentrada=false;
          document.addEventListener('click', async e=>{
            const b=e.target.closest('button');
            if(!b || reentrada || b.textContent.trim()!=='Guardar contrato') return;
            e.preventDefault(); e.stopImmediatePropagation();
            const fondo=document.createElement('div'); fondo.style.cssText='position:fixed;inset:0;background:#0008;z-index:2147483647;display:grid;place-items:center';
            const caja=document.createElement('div'); caja.style.cssText='background:white;color:#173b2c;padding:24px;border-radius:8px;max-width:460px';
            const mensaje=document.createElement('p'); mensaje.textContent='¿Guardar contrato FICTICIO de prueba local? No acredita una firma real.';
            const no=document.createElement('button'); no.type='button'; no.textContent='Cancelar'; no.onclick=()=>fondo.remove();
            const si=document.createElement('button'); si.type='button'; si.textContent='Confirmar'; si.onclick=async()=>{fondo.remove();await window.contrato_accion_prueba('guardar');reentrada=true;b.click();reentrada=false;};
            caja.append(mensaje,no,si);fondo.append(caja);document.body.append(fondo);
          },true);
          const b=document.createElement('button'); b.type='button'; b.textContent='Terminar revisión';
          b.style.cssText='position:fixed;right:20px;bottom:20px;z-index:2147483646;padding:12px;background:#214f3d;color:white;';
          b.onclick=()=>window.contrato_accion_prueba('terminar'); document.body.append(b);
        }''')
        print('Revisa los documentos sintéticos, pulsa Guardar contrato, confirma y luego pulsa Terminar revisión.', flush=True)
        while not self.terminar and not page.is_closed():
            try: page.wait_for_timeout(250)
            except Exception:
                if not page.is_closed(): raise
        self.autorizar=False

    def ejecutar(self, page, ident, convocatoria):
        seleccionada = self.expediente_local(ident, convocatoria)
        self.ident = seleccionada['id']
        ruta = f'/tecnica/adhesion/{self.ident}'
        fila = api_get(page, ruta)
        piezas = self.validar_detalle(fila, seleccionada)
        self.evidencia.resultado.update({'programa': self.programa, 'solicitud_id': self.ident,
                                         'convocatoria_id': seleccionada['convocatoria_id'], 'estado_inicial': seleccionada['estado']})
        if fila['adhesion'] == 'falta_proyecto':
            raise RuntimeError('RHF requiere el proyecto técnico ajustado antes de elaborar el contrato.')
        page.goto(f'{BASE}/tramite/adhesion/{self.ident}')
        page.get_by_role('heading', name='Archivos de esta solicitud', exact=True).wait_for(timeout=15000)
        if fila['adhesion'] == 'pendiente':
            form = page.locator('section.bloque form')
            form.wait_for(timeout=15000)
            archivos = {}
            for pieza in piezas:
                clave = pieza['clave']
                if pieza.get('documento_id'):
                    continue
                archivo = self.evidencia.carpeta / f'ADHESION_{clave.upper()}_FICTICIA_SIN_VALIDEZ.pdf'
                pdf_ficticio(archivo)
                form.locator(f'input[type=file][name="{clave}"]').set_input_files(str(archivo))
                archivos[clave] = str(archivo)
            if self.programa == 'PSA':
                form.locator('select[name=instrumento]').select_option('adhesion')
            if fila.get('pide_clabe'):
                # Deliberately synthetic values; this code never initiates a payment.
                if not fila.get('banco'):
                    form.locator('select[name=banco]').select_option('BBVA México')
                if not fila.get('cuenta'):
                    form.locator('input[name=cuenta]').fill('0000000000')
                if not fila.get('clabe'):
                    form.locator('input[name=clabe]').fill('000000000000000000')
            self.evidencia.resultado['archivos_ficticios'] = archivos
            self.evidencia.captura(page, 'adhesion_preparada')
            self.revisar(page)
        else:
            self.evidencia.captura(page, 'adhesion_existente')
        if page.is_closed():
            raise RuntimeError('Se cerró el navegador antes de comprobar la persistencia. Reintenta; no se duplicarán documentos existentes.')
        actual = api_get(page, ruta)
        piezas_finales = self.validar_detalle(actual, seleccionada)
        ok = (actual['adhesion'] == 'en_expediente' and
              {p['clave'] for p in piezas_finales} == {p['clave'] for p in piezas} and
              all(p.get('documento_id') for p in piezas_finales))
        if actual.get('pide_clabe'):
            ok = ok and bool(actual.get('banco')) and bool(actual.get('cuenta')) and bool(re.fullmatch(r'[0-9]{18}', str(actual.get('clabe') or '')))
        self.evidencia.captura(page, 'adhesion_resultado')
        final = self.expediente_local(self.ident, seleccionada['convocatoria_id'])
        self.evidencia.resultado.update({'estado_final': final['estado'], 'adhesion': actual['adhesion'],
                                         'piezas': [{'clave': p['clave'], 'documento_id': p.get('documento_id')} for p in piezas_finales],
                                         'contrato_guardado': bool(ok), 'persistencia_verificada': bool(ok),
                                         'formalizado': False})
        self.evidencia.registrar('Adhesión', 'PASS' if ok else 'BLOCKED',
                                 'Contrato de adhesión y piezas persistidas por API.' if ok else 'No se confirmó la carga completa.')
        if ok:
            self.evidencia.registrar('Formalización', 'BLOCKED',
                'La ruta de adhesión no confirma ContratoExpediente.formalizado. No se avanzará a Seguimiento hasta verificar esa operación por el flujo correspondiente.')

    def run(self):
        parser=argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--programa',type=str.upper,choices=PROGRAMAS,default='CC')
        parser.add_argument('--correo',default='area_tecnica@example.test')
        parser.add_argument('--id',type=int,required=True)
        parser.add_argument('--convocatoria-id',type=int)
        args=parser.parse_args()
        if args.id<=0 or (args.convocatoria_id is not None and args.convocatoria_id<=0) or not args.correo.lower().endswith('@example.test'):
            parser.error('ID positivo y cuenta ficticia requeridos.')
        self.programa=args.programa
        self.evidencia.programa=self.programa
        self.evidencia.carpeta=ROOT/'evidencias'/self.programa/'contratos'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.evidencia.carpeta.mkdir(parents=True)
        self.evidencia.resultado.update({'programa':self.programa,'solicitud_id':args.id})
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=False)
                try:
                    page=browser.new_page(viewport={'width':1440,'height':1100},service_workers='block')
                    page.set_default_timeout(10000)
                    self.seguridad(page)
                    self.login(page,args.correo)
                    self.ejecutar(page,args.id,args.convocatoria_id)
                except Exception:
                    try: self.evidencia.captura(page,'error')
                    except Exception: pass
                    raise
                finally: browser.close()
        except Exception as exc:
            self.evidencia.registrar('Ejecución','BLOCKED',str(exc))
        finally:
            datos=json.dumps(self.evidencia.resultado,ensure_ascii=False,indent=2)
            (self.evidencia.carpeta/'resultado.json').write_text(datos,encoding='utf-8')
            destino=os.environ.get(f'{self.programa}_FLUJO_CONTRATO_RESULTADO') or os.environ.get('CC_FLUJO_CONTRATO_RESULTADO')
            if destino: Path(destino).write_text(datos,encoding='utf-8')
            print(f'Evidencia: {self.evidencia.carpeta}',flush=True)
        if not self.evidencia.resultado.get('formalizado') or any(x['estado'] in ('FAIL','BLOCKED') for x in self.evidencia.resultado['resultados']):
            raise SystemExit(1)
