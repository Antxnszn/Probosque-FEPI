"""Operaciones gráficas y evidencias de solicitudes locales CC y PSA."""

import json

import os

import re

from math import ceil

from time import monotonic

from pathlib import Path

from urllib.parse import urlparse

from pypdf import PdfWriter

from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from cc_automation.comun.registro_solicitante import CASOS, fill_case, login, find_convocatoria, api_get

from cc_automation.comun.geometria import generar

from cc_automation.comun.datos import DatosFicticios



from cc_automation.comun.modelos import PASOS
from cc_automation.comun.cuentas_programa import CUENTAS_POR_PROGRAMA
from playwright.sync_api import expect





def pdf_ficticio(path):

    writer = PdfWriter(); page = writer.add_blank_page(width=612, height=792)

    font = DictionaryObject({NameObject('/Type'):NameObject('/Font'),NameObject('/Subtype'):NameObject('/Type1'),NameObject('/BaseFont'):NameObject('/Helvetica-Bold')})

    page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'):DictionaryObject({NameObject('/F1'):writer._add_object(font)})})

    stream = DecodedStreamObject(); stream.set_data(b'BT /F1 17 Tf 35 700 Td (DOCUMENTO FICTICIO - PRUEBA DE SOFTWARE) Tj 0 -28 Td (SIN VALIDEZ OFICIAL) Tj ET')

    page[NameObject('/Contents')] = writer._add_object(stream)

    with path.open('wb') as f: writer.write(f)





def campo(scope, label, selector='input'):

    return scope.locator('label').filter(has_text=re.compile(r'^' + re.escape(label) + r'\s*\*?\s*$')).locator('xpath=..').locator(selector)





def registro(page, resultado, etapa, estado, esperado='', observado='', clase=''):

    resultado['resultados'].append(dict(etapa=etapa, estado=estado, esperado=esperado, observado=str(observado), origen=clase))

    print(f'[{estado}] {etapa}: {observado}', flush=True)





class FlujoCC:

    registro = staticmethod(registro)



    def ejecutar(self, page, config, carpeta, resultado):

        # Solo permite escrituras locales durante el guardado y envío controlados.

        if not str(config['correo']).strip().lower().endswith('@example.test'):

            raise RuntimeError('La automatización solo admite cuentas sintéticas @example.test.')

        programa = config.get('programa', 'CC').upper()
        if programa not in ('CC', 'PSA'):
            raise ValueError(f'Flujo no implementado: {programa}')
        if not any(c.correo.lower() == config['correo'].lower() and c.tipo == config['tipo']
                   for c in CUENTAS_POR_PROGRAMA[programa]):
            raise RuntimeError('La cuenta no corresponde al programa y tipo seleccionados.')
        resultado['programa'] = programa
        permiso = {'persistir': False, 'enviar': False}

        def route(r):

            req = r.request; u = urlparse(req.url)

            if u.scheme not in ('http','https') or u.hostname not in ('localhost','127.0.0.1','::1'):

                return r.abort()

            if req.method not in ('GET','HEAD','OPTIONS'):

                sesion = u.path.endswith('/sesion')

                consulta = u.path.endswith('/solicitudes/requisitos-documentales')

                envio = u.path.endswith('/enviar')

                if not (sesion or consulta or (permiso['persistir'] and (not envio or permiso['enviar']))):

                    mensaje = 'Confirma la acción en el navegador para continuar.'

                    resultado.setdefault('escrituras_bloqueadas', []).append({'metodo': req.method, 'ruta': u.path, 'motivo': mensaje})

                    return r.fulfill(status=403, content_type='application/json', body=json.dumps({'detail': mensaje}))

            return r.continue_()

        page.route('**/*', route)

        page.on('requestfailed', lambda req: resultado.setdefault('fallos_red', []).append({'metodo': req.method, 'url': req.url.split('?')[0], 'detalle': req.failure}) if urlparse(req.url).hostname in ('localhost','127.0.0.1','::1') else None)

        page.on('response', lambda r: resultado['http_errores'].append({'status':r.status,'url':r.url.split('?')[0], 'metodo':r.request.method}) if r.status >= 400 else None)

        login(page, config['correo'], config['password'])

        conv = find_convocatoria(page, config['convocatoria_id'], programa)

        resultado['convocatoria_id'] = conv['id']

        existentes = api_get(page, '/solicitudes')

        predio = f"PREDIO FICTICIO {config['escenario']}"

        repetidas = [s for s in existentes if s.get('programa') == programa and s.get('convocatoria_id') == conv['id'] and s.get('nombre_predio') == predio]

        if repetidas:

            raise RuntimeError(f"Ya existe una solicitud para este escenario: {[s.get('id') for s in repetidas]}. No se creará otra.")

        page.goto(f"http://localhost:8080/tramite/solicitudes/nueva?convocatoria={conv['id']}&programa={programa}")

        card = page.locator('.form-card'); card.wait_for()
        if programa == 'PSA':
            expect(card.get_by_text(conv['titulo'], exact=False)).to_be_visible(timeout=10000)

        def captura(i):

            path = carpeta / f'{i+1:02d}_{PASOS[i].replace(" ", "_")}.png'

            page.screenshot(path=str(path), full_page=True)

            resultado['capturas'].append(str(path))

            resultado.setdefault('campos_por_etapa', {})[PASOS[i]] = card.locator('input, select, textarea').evaluate_all('els => els.map(e => ({tipo:e.type, etiqueta:e.getAttribute("aria-label") || e.closest("label")?.innerText || e.parentElement?.querySelector("label")?.innerText || e.name, valor:e.type === "file" ? Array.from(e.files).map(f => f.name) : e.value, marcado:e.type === "checkbox" || e.type === "radio" ? e.checked : null, deshabilitado:e.disabled}))')

        def siguiente(): card.get_by_role('button',name='Siguiente',exact=True).click()

        card.get_by_role('radio',name='Sí' if config['folio'] else 'No',exact=True).check()

        if config['folio']: campo(card,'Folios de refrendo / mantenimiento (2023, 2024, 2025)').fill(config['folio'])

        captura(0); siguiente()

        datos = DatosFicticios()

        caso = datos.crear(config['tipo'], programa)

        resultado['personas_ficticias'] = {k: v for k, v in caso.items() if k in ('titular','segunda','secretaria','tesoreria')}

        fill_case(card, caso, config['grupos']); captura(1); siguiente()

        campo(card,'Nombre del predio').fill(predio)

        card.locator('select').first.select_option(label=config['municipio'])

        campo(card,'Población o localidad').fill('Localidad ficticia de prueba')

        areas = float(config.get('superficie_ha', 30.0)) if programa == 'PSA' else (0.5 if config['escenario']=='CC-TEST-07' else 2.0)
        resultado['superficie_objetivo_ha'] = areas

        paths = generar(config['municipio'],areas,carpeta)

        card.locator('input[type=file][multiple]').set_input_files([str(p) for p in paths[:3]])

        card.locator('input[name=pmf]').nth(1).check(); card.locator('input[name=certificado]').nth(1).check()

        captura(2); siguiente()

        if programa == 'PSA':
            self.capturar_tecnica_psa(page, card, config, resultado, areas)
        else:
            total = campo(card,'Superficie total a incorporar al programa (ha)').input_value()

            if not total: raise RuntimeError('El sistema no calculó la superficie del shapefile.')

            observada = float(total)

            registro(page,resultado,'Superficie geométrica','PASS' if abs(observada-areas)<0.03 else 'FAIL',areas,observada,'sistema')

            for label, valor in [('Plantación Forestal Comercial. Maderable (ha)','0'),('Navideña (ha)','0'),('Reforestación (ha)',total)]: campo(card,label).fill(valor)

            if config['escenario'] == 'CC-TEST-07':

                registro(page,resultado,'Límite de superficie','NOT_VERIFIED','Evaluación técnica de 0.5 ha','La interfaz permitió continuar; no se ha dictaminado el predio.','sistema')

            if config['escenario'] == 'CC-TEST-08':

                registro(page,resultado,'Datos técnicos incompatibles','NOT_IMPLEMENTED','Capturar edad, densidad y cobertura incompatibles','Esos campos no están disponibles en el registro inicial.','sistema')

        captura(3); siguiente()

        # Cada fila de FO-PB-502 se presenta con la misma secuencia de campos.

        count = campo(card,'Fecha de nacimiento').count()

        curps = {}

        for i in range(count):

            identidad = (campo(card,'Nombre(s)').nth(i).input_value(), campo(card,'Primer apellido').nth(i).input_value())

            if identidad not in curps: curps[identidad] = datos.curp_prueba()

            for label,value in [('Fecha de nacimiento','1990-01-01'),('Clave o folio de la identificación',f'FICTICIO-{i+1}'),('CURP',curps[identidad]),('Nacionalidad','Mexicana'),('Entidad de nacimiento','Estado de México'),('Calle','Calle ficticia de prueba'),('Número exterior','1'),('Colonia','Colonia ficticia'),('Código postal','50000'),('Correo',f'persona{i+1}@example.test'),('Teléfono fijo','0000000000'),('Celular','0000000001'),('Red social',f'perfil-ficticio-{i+1}.invalid')]:

                campo(card,label).nth(i).fill(value)

            for label,value in [('Sexo','Hombre'),('Tipo de identificación','otra'),('Estado civil','Soltero(a)'),('Grado de estudios','Licenciatura')]:

                campo(card,label,'select').nth(i).select_option(value)

        captura(4); siguiente()

        card.locator('input[name=documentacion]').nth(1).check()

        page.wait_for_timeout(800)
        if programa == 'PSA':
            card.locator('.doc-row').first.wait_for(state='visible', timeout=10000)
            if card.get_by_text('No se pudieron consultar los requisitos:', exact=False).count():
                raise RuntimeError('No fue posible consultar los requisitos PSA.')

        pdf = carpeta / 'DOCUMENTO_FICTICIO_SIN_VALIDEZ.pdf'; pdf_ficticio(pdf)

        rows = card.locator('.doc-row')

        for i in range(rows.count()):
            row = rows.nth(i)
            texto = row.inner_text()

            if config['escenario'] == 'CC-TEST-06' and i == 0:
                continue

            if (
                    config.get('programa', 'CC') == 'PSA'
                    and 'Certificado de Manejo Forestal' in texto
                    and 'Opcional' in texto
            ):
                print(
                    '[OMITIDO] Certificado de Manejo Forestal: '
                    'no aplica al escenario sin certificado.',
                    flush=True
                )
                continue

            row.locator('input[type=file]').set_input_files(str(pdf))

        resultado['documentos_ui'] = rows.all_inner_texts()

        if config['escenario'] == 'CC-TEST-06':

            registro(page,resultado,'Documento omitido','PASS','Un archivo sin seleccionar',rows.nth(0).inner_text(),'automatización')

        captura(5); siguiente()

        if config['escenario'] != 'CC-TEST-06':

            for box in card.locator('.declaration-list input[type=checkbox]').all(): box.check()

        captura(6); siguiente()

        captura(7)

        resumen = card.locator('.review-grid').inner_text(); resultado['resumen'] = resumen

        print('\nRESUMEN MOSTRADO\n'+resumen,flush=True)

        registro(page,resultado,'Comparación exhaustiva del resumen','NOT_VERIFIED','Comparar todos los campos capturados','Solo se comprueban automáticamente nombre del predio, municipio y tipo.','automatización')

        for valor in [predio,config['municipio'],CASOS[config['tipo']]['tipo']]:

            registro(page,resultado,'Resumen '+valor,'PASS' if valor in resumen else 'FAIL',valor,'Presente' if valor in resumen else 'Ausente','sistema')

        if programa == 'CC':
            registro(page,resultado,'Edad, densidad y cobertura en registro','NOT_IMPLEMENTED','Campos de captura CC','No aparecen en la etapa de registro; corresponden a evaluación técnica.','sistema')
        else:
            registro(page, resultado, 'Elegibilidad PSA', 'NOT_VERIFIED', 'Evaluación posterior de campo y gabinete', 'Polígono y documentos sintéticos; no acreditan cobertura ni elegibilidad real.', 'prueba')
            if any(x['estado'] in ('FAIL', 'BLOCKED') for x in resultado['resultados']):
                raise RuntimeError('Hay validaciones fallidas; no se autorizará persistir.')

        registro(page,resultado,'FO-PB-501 y FO-PB-502 generados','NOT_VERIFIED','Comprobar generación y persistencia','Requiere guardar una solicitud y consultar sus archivos.','sistema')

        self.persistir_y_enviar(page, card, config, carpeta, resultado, conv, predio, permiso)



    @staticmethod
    def capturar_tecnica_psa(page, card, config, resultado, areas):
        """PSA sin fondos concurrentes; superficie declarada sintética, no medición oficial."""
        expect(card.get_by_text('Pago por Servicios Ambientales Hidrológicos del Estado de México (PSAHEM)', exact=True)).to_be_visible()
        valores = {
            'Superficie a incorporar a la convocatoria Estatal (ha)': str(areas),
            'Año de convenio': '',
            'Superficie (ha)': '',
            'Observaciones': 'PRUEBA FICTICIA PSA 2026. Sin fondos concurrentes declarados.',
        }
        for etiqueta, valor in valores.items():
            entrada = campo(card, etiqueta)
            expect(entrada).to_have_count(1)
            entrada.fill(valor)
            expect(entrada).to_have_value(valor)
        resultado['datos_tecnicos_psa'] = valores
        registro(page, resultado, 'Captura técnica PSA', 'PASS', valores, 'Campos verificados en interfaz', 'automatización')
        registro(page, resultado, 'Superficie geográfica PSA', 'NOT_VERIFIED', areas, 'Pendiente comparar superficie persistida por API.', 'sistema')

    def persistir_y_enviar(self, page, card, config, carpeta, resultado, conv, predio, permiso):

        """Deja que la persona decida en la interfaz; no ejecuta operaciones de escritura."""

        from urllib.request import Request, urlopen
        programa = config.get('programa', 'CC').upper()



        token = page.evaluate("localStorage.getItem('fepi_tramite_token')")

        if not token:

            raise RuntimeError('No hay sesión disponible para verificar el estado final.')

        control = {'terminar': False, 'accion': None}



        def autorizar(source, accion):

            if accion in ('guardar', 'enviar'):

                permiso['persistir'] = True

                permiso['enviar'] = accion == 'enviar'

                control['accion'] = accion

            elif accion in ('terminar', 'descartar'):

                control['terminar'] = True

                if control['accion'] is None:

                    control['accion'] = accion

            return True



        page.expose_binding('cc_autorizar_accion', autorizar)

        script = r'''() => {

            if (window.__ccControlManual) return;

            window.__ccControlManual = true;

            let reentrada = false;

            function confirmar(titulo, texto, continuar) {

                const fondo = document.createElement('div');

                fondo.style.cssText = 'position:fixed;inset:0;background:rgba(0,0,0,.55);z-index:2147483647;display:grid;place-items:center';

                const caja = document.createElement('div');

                caja.style.cssText = 'background:white;color:#173b2c;padding:24px;border-radius:8px;max-width:440px;font:16px sans-serif';

                const encabezado = document.createElement('h2'); encabezado.textContent = titulo;

                const mensaje = document.createElement('p'); mensaje.textContent = texto;

                const cancelar = document.createElement('button'); cancelar.textContent = 'Cancelar';

                const aceptar = document.createElement('button'); aceptar.textContent = 'Confirmar';

                cancelar.type = aceptar.type = 'button';

                cancelar.style.cssText = aceptar.style.cssText = 'margin:10px;padding:10px';

                cancelar.onclick = () => fondo.remove();

                aceptar.onclick = async () => { fondo.remove(); await continuar(); };

                caja.append(encabezado, mensaje, cancelar, aceptar); fondo.append(caja); document.body.append(fondo);

            }

            document.addEventListener('click', e => {

                const boton = e.target.closest('button');

                if (!boton || reentrada) return;

                const texto = boton.textContent.trim();

                if (texto !== 'Guardar borrador' && texto !== 'Enviar') return;

                e.preventDefault(); e.stopImmediatePropagation();

                const accion = texto === 'Enviar' ? 'enviar' : 'guardar';

                confirmar(texto, accion === 'enviar' ? '¿Autorizas enviar esta solicitud de prueba?' : '¿Autorizas guardar este borrador de prueba?', async () => {

                    await window.cc_autorizar_accion(accion);

                    reentrada = true; boton.click(); reentrada = false;

                });

            }, true);

            function agregarControl() {

                if (document.getElementById('cc-terminar-revision')) return;

                const boton = document.createElement('button');

                boton.id = 'cc-terminar-revision'; boton.type = 'button';

                boton.textContent = location.pathname.endsWith('/nueva') ? 'Descartar captura' : 'Terminar revisión';

                boton.style.cssText = 'position:fixed;right:20px;bottom:20px;z-index:2147483646;padding:12px;background:#214f3d;color:white;border:0;border-radius:6px;cursor:pointer';

                boton.onclick = () => {

                    const nueva = location.pathname.endsWith('/nueva');

                    confirmar(nueva ? 'Descartar captura' : 'Terminar revisión', nueva ? 'Se cerrará la captura no guardada. No se eliminarán expedientes existentes.' : 'Se cerrará la revisión. El expediente guardado conservará su estado.', async () => {

                        await window.cc_autorizar_accion(nueva ? 'descartar' : 'terminar');

                    });

                };

                document.body.append(boton);

            }

            if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', agregarControl, {once:true});

            else agregarControl();

        }'''

        page.add_init_script('(' + script + ')()')

        page.evaluate(script)

        print('\n[INFO] En Chromium puedes revisar y usar Guardar borrador, Enviar o Descartar captura.', flush=True)

        print('[INFO] Cada acción solicita confirmación en el navegador. No existe borrado de solicitudes guardadas en esta interfaz.', flush=True)

        try:

            while not control['terminar'] and not page.is_closed():

                page.wait_for_timeout(250)

        except Exception:

            if not page.is_closed():

                raise

        finally:

            permiso['persistir'] = False

            permiso['enviar'] = False



        resultado['accion_seleccionada'] = control['accion'] or 'cerrar'

        try:

            request = Request('http://localhost:8080/api/tramite/v1/solicitudes', headers={'Authorization': 'Bearer ' + token, 'Accept': 'application/json'})

            with urlopen(request, timeout=15) as respuesta:

                filas = json.load(respuesta)

            coinciden = [s for s in filas if s.get('programa') == programa and s.get('convocatoria_id') == conv['id'] and s.get('nombre_predio') == predio]

            resultado['solicitudes_encontradas'] = [{'id': s.get('id'), 'estado': s.get('estado'), 'prefolio': s.get('prefolio')} for s in coinciden]

            if len(coinciden) > 1:

                registro(page, resultado, 'Verificación final', 'FAIL', 'Una solicitud como máximo', resultado['solicitudes_encontradas'], 'sistema')

            elif len(coinciden) == 1:

                fila = coinciden[0]

                resultado.update({'solicitud_id': fila.get('id'), 'estado_final': fila.get('estado'), 'prefolio': fila.get('prefolio')})

                registro(page, resultado, 'Estado final', 'PASS', 'Estado consultado por API', resultado['solicitudes_encontradas'], 'sistema')
                if programa == 'PSA':
                    if fila.get('superficie_ha') is None:
                        registro(page, resultado, 'Superficie persistida PSA', 'NOT_VERIFIED', resultado['superficie_objetivo_ha'], 'API de bandeja sin superficie', 'sistema')
                    else:
                        observada = float(fila['superficie_ha'])
                        resultado['superficie_persistida_ha'] = observada
                        registro(page, resultado, 'Superficie persistida PSA', 'PASS' if abs(observada - resultado['superficie_objetivo_ha']) < 0.10 else 'FAIL', resultado['superficie_objetivo_ha'], observada, 'sistema')

            else:

                registro(page, resultado, 'Estado final', 'NOT_VERIFIED', 'Sin escritura', 'No se encontró expediente para esta captura.', 'sistema')

        except Exception as exc:

            registro(page, resultado, 'Verificación final', 'NOT_VERIFIED', 'Consultar estado sin repetir escrituras', str(exc), 'sistema')



FlujoSolicitud = FlujoCC
