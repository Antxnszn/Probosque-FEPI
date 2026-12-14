"""Pruebas locales de solicitudes CC, PSA, RHF, PS y MFS.

CC/PSA conservan FlujoSolicitud. RHF/PS/MFS utilizan las mismas funciones
comunes y un adaptador de captura específico. Las escrituras son manuales.
"""
import argparse
import json
import logging
import math
import os
import re
from dataclasses import asdict
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright, expect
from cc_automation.comun.flujo import FlujoSolicitud, campo, pdf_ficticio
from cc_automation.comun.modelos import Configuracion, Evidencia, ESCENARIOS, ROOT, PASOS
from cc_automation.comun.cuentas import SelectorSolicitantes
from cc_automation.comun.cuentas_programa import CUENTAS_POR_PROGRAMA
from cc_automation.comun.registro_solicitante import CASOS, elegir_caso, fill_case, login, find_convocatoria, api_get
from cc_automation.comun.datos import DatosFicticios
from cc_automation.comun.geometria import generar

logger = logging.getLogger(__name__)
PROGRAMAS = ('CC', 'PSA', 'RHF', 'PS', 'MFS')
TIPOS = ('propietario', 'poseedor', 'otro', 'sociedad', 'nucleo_agrario')
MUNICIPIOS = dict(zip(TIPOS, ('Almoloya de Juárez', 'Calimaya', 'Temoaya', 'Isidro Fabela', 'Jilotzingo')))
SUPERFICIES = {'PSA': 30.0, 'RHF': 5.0, 'PS': 2.0, 'MFS': 10.0}
BASE = 'http://localhost:8080'


def escenarios_programa(programa):
    if programa == 'CC':
        return {e.codigo: e.tipo for e in ESCENARIOS}
    return {f'{programa}-TEST-{i:02d}': tipo for i, tipo in enumerate(TIPOS, 1)}


def valores_tecnicos(programa, total):
    """Un concepto base sintético, no una afirmación de elegibilidad normativa."""
    if programa == 'RHF':
        return {
            'Restauración Forestal Integral. Modalidad uno (ha)': total,
            'Modalidad dos (ha)': '0', 'Bosques de Agua (ha)': '0',
            'Preservación de reforestaciones establecidas 2023 (ha)': '0',
            '2024 (ha)': '0', '2025 (ha)': '0',
        }
    if programa == 'PS':
        return {
            'Plantación Forestal Comercial Maderable y No Maderable (ha)': total,
            'Maderable (ha)': total, 'Navideño (ha)': '0', 'Agave (ha)': '0',
            'Celulósico (ha)': '0', 'Dendroenergéticos (ha)': '0',
            'Follaje (ha)': '0', 'Biocombustible (ha)': '0', 'Agroforestal (ha)': '0',
            'Otros (ha)': '0', 'Superficie 2023 (ha)': '0', 'Superficie 2024 (ha)': '0',
            'Superficie 2025 (ha)': '0', 'Año de establecimiento': 'No aplica',
            'Superficie solicitada (ha)': '0',
        }
    if programa == 'MFS':
        return {
            'Nombre': 'Prestador ficticio de prueba', 'Registro Forestal Nacional. Libro': '1',
            'Tipo': 'Prueba sin validez', 'Volumen': '1', 'Número': '1', 'Año': '2026',
            'Domicilio': 'Domicilio ficticio de prueba', 'Teléfono': '0000000000',
            'Correo electrónico': 'prestador.ficticio@example.test',
        }
    raise ValueError(f'Adaptador técnico no disponible: {programa}')


class FlujoMultiprograma(FlujoSolicitud):
    """Adaptador de los tres programas nuevos, sin cambiar el flujo CC/PSA."""

    def ejecutar(self, page, config, carpeta, resultado):
        programa = config['programa']
        if programa in ('CC', 'PSA'):
            return super().ejecutar(page, config, carpeta, resultado)
        if programa not in ('RHF', 'PS', 'MFS'):
            raise ValueError('Programa desconocido')
        if not any(c.correo.lower() == config['correo'].lower() and c.tipo == config['tipo']
                   for c in CUENTAS_POR_PROGRAMA[programa]):
            raise RuntimeError('Cuenta ficticia incompatible con programa o tipo.')
        permiso = {'persistir': False, 'enviar': False}
        control = {'creacion': False, 'envio': False, 'id': None, 'convocatoria': None}
        predio = f"PREDIO FICTICIO {config['escenario']}"
        prefijo = '/api/tramite/v1'

        def proteger(r):
            req = r.request
            u = urlparse(req.url)
            if u.scheme not in ('http', 'https') or u.hostname not in ('localhost', '127.0.0.1', '::1'):
                return r.abort()
            if req.method in ('GET', 'HEAD', 'OPTIONS'):
                return r.continue_()
            ruta = u.path
            if req.method == 'POST' and ruta in (prefijo + '/sesion', prefijo + '/solicitudes/requisitos-documentales'):
                return r.continue_()
            autorizada = False
            if permiso['persistir'] and req.method == 'POST' and ruta == prefijo + '/solicitudes' and not control['creacion']:
                try:
                    cuerpo = req.post_data_json
                    autorizada = (cuerpo.get('programa') == programa and cuerpo.get('convocatoria_id') == control['convocatoria']
                                  and cuerpo.get('nombre_predio') == predio)
                except Exception:
                    autorizada = False
                if autorizada:
                    # No reintentar una creación de resultado incierto.
                    control['creacion'] = True
                    try:
                        respuesta_creacion = r.fetch(max_redirects=0)
                        if respuesta_creacion.ok:
                            fila = respuesta_creacion.json()
                            if (fila.get('programa') == programa and fila.get('convocatoria_id') == control['convocatoria']
                                    and fila.get('nombre_predio') == predio):
                                control['id'] = fila.get('id')
                        return r.fulfill(response=respuesta_creacion)
                    except Exception as exc:
                        resultado.setdefault('errores_playwright', []).append('Creación de resultado incierto: ' + str(exc))
                        return r.abort()
            elif permiso['persistir'] and control['id'] is not None:
                base = f"{prefijo}/solicitudes/{control['id']}"
                autorizada = (req.method == 'PATCH' and ruta == base) or (
                    req.method == 'POST' and ruta.startswith(base + '/') and
                    (ruta[len(base)+1:] in ('shapefile', 'poligono', 'archivos') or
                     (ruta == base + '/enviar' and permiso['enviar'] and not control['envio'])))
                if autorizada and ruta == base + '/enviar':
                    control['envio'] = True
            if autorizada:
                return r.continue_()
            resultado.setdefault('escrituras_bloqueadas', []).append({'metodo': req.method, 'ruta': ruta})
            return r.fulfill(status=403, content_type='application/json', body=json.dumps({'detail': 'Escritura no autorizada o duplicada en prueba local.'}))

        def respuesta(r):
            ruta = urlparse(r.url).path
            if r.status >= 400:
                resultado['http_errores'].append({'status': r.status, 'ruta': ruta, 'metodo': r.request.method})

        page.route('**/*', proteger)
        page.on('response', respuesta)
        login(page, config['correo'], config['password'])
        conv = find_convocatoria(page, config['convocatoria_id'], programa)
        control['convocatoria'] = conv['id']
        resultado['convocatoria_id'] = conv['id']
        existentes = api_get(page, '/solicitudes')
        coinciden = [s for s in existentes if s.get('programa') == programa and s.get('convocatoria_id') == conv['id'] and s.get('nombre_predio') == predio]
        if coinciden:
            raise RuntimeError(f"Escenario existente: {[s.get('id') for s in coinciden]}. Selecciona el expediente con e; no se creará otro.")
        page.goto(f"{BASE}/tramite/solicitudes/nueva?convocatoria={conv['id']}&programa={programa}")
        card = page.locator('.form-card')
        card.wait_for()
        expect(card.get_by_text(conv['titulo'], exact=False)).to_be_visible(timeout=10000)

        def captura(i):
            path = carpeta / f'{i+1:02d}_{PASOS[i].replace(" ", "_")}.png'
            page.screenshot(path=str(path), full_page=True)
            resultado['capturas'].append(str(path))
            resultado.setdefault('campos_por_etapa', {})[PASOS[i]] = card.locator('input, select, textarea').evaluate_all('els => els.map(e => ({tipo:e.type, etiqueta:e.getAttribute("aria-label") || e.closest("label")?.innerText || e.parentElement?.querySelector("label")?.innerText || e.name, valor:e.type === "file" ? Array.from(e.files).map(f => f.name) : e.value, marcado:e.checked, deshabilitado:e.disabled}))')

        def siguiente(i):
            captura(i)
            boton = card.get_by_role('button', name='Siguiente', exact=True)
            expect(boton).to_be_enabled(timeout=10000)
            boton.click()
            expect(card.locator('.form-title .number')).to_have_text(str(i+2))

        card.locator('input[name="refrendo"]').nth(1).check()
        siguiente(0)
        datos = DatosFicticios()
        caso = datos.crear(config['tipo'], programa)
        fill_case(card, caso, config['grupos'])
        siguiente(1)
        campo(card, 'Nombre del predio').fill(predio)
        card.locator('select').first.select_option(label=config['municipio'])
        campo(card, 'Población o localidad').fill('Localidad ficticia de prueba')
        areas = config['superficie_ha']
        resultado['superficie_objetivo_ha'] = areas
        paths = generar(config['municipio'], areas, carpeta)
        card.locator('input[type=file][multiple]').set_input_files([str(p) for p in paths[:3]])
        card.locator('input[name=pmf]').nth(1).check()
        card.locator('input[name=certificado]').nth(1).check()
        siguiente(2)
        total = str(areas)
        if programa in ('RHF', 'PS'):
            entrada = campo(card, 'Superficie total a incorporar al programa (ha)')
            expect(entrada).to_have_value(re.compile(r'^\d+(?:\.\d+)?$'), timeout=10000)
            total = entrada.input_value()
            observada = float(total)
            self.registro(page, resultado, 'Superficie geométrica', 'PASS' if abs(observada-areas)<0.1 else 'FAIL', areas, observada, 'sistema')
        valores = valores_tecnicos(programa, total)
        for etiqueta, valor in valores.items():
            entrada = campo(card, etiqueta)
            expect(entrada).to_have_count(1)
            entrada.fill(valor)
            expect(entrada).to_have_value(valor)
        if programa == 'MFS':
            card.get_by_role('checkbox', name='Maderable', exact=True).check()
            expect(card.get_by_role('checkbox', name='Maderable', exact=True)).to_be_checked()
            resultado['concepto_base'] = 'ETF maderable'
        elif programa == 'PS':
            card.get_by_role('checkbox', name='El predio se encuentra beneficiado por otro programa federal, estatal o municipal, con el mismo propósito', exact=True).uncheck()
            resultado['concepto_base'] = 'Plantación comercial maderable'
        else:
            resultado['concepto_base'] = 'Restauración forestal integral modalidad uno'
        resultado['datos_tecnicos_sinteticos'] = valores
        self.registro(page, resultado, 'Captura técnica', 'PASS', programa, 'Campos del escenario llenados y verificados en UI', 'automatización')
        self.registro(page, resultado, 'Elegibilidad normativa', 'NOT_VERIFIED', 'Revisión del concepto por área competente', 'Datos sintéticos; no acreditan elegibilidad.', 'prueba')
        siguiente(3)
        count = campo(card, 'Fecha de nacimiento').count()
        if not count:
            raise RuntimeError('FO-PB-502 sin personas visibles.')
        curps = {}
        for i in range(count):
            identidad = tuple(campo(card, k).nth(i).input_value() for k in ('Nombre(s)', 'Primer apellido', 'Segundo apellido'))
            if identidad not in curps:
                curps[identidad] = datos.curp_prueba()
            for etiqueta, valor in [('Fecha de nacimiento','1990-01-01'),('Clave o folio de la identificación',f'FICTICIO-{i+1}'),('CURP',curps[identidad]),('Nacionalidad','Mexicana'),('Entidad de nacimiento','Estado de México'),('Calle','Calle ficticia de prueba'),('Número exterior','1'),('Colonia','Colonia ficticia'),('Código postal','50000'),('Correo',f'persona{i+1}@example.test'),('Teléfono fijo','0000000000'),('Celular','0000000001'),('Red social',f'perfil-ficticio-{i+1}.invalid')]:
                campo(card, etiqueta).nth(i).fill(valor)
            for etiqueta, valor in [('Sexo','Hombre'),('Tipo de identificación','otra'),('Estado civil','Soltero(a)'),('Grado de estudios','Licenciatura')]:
                campo(card, etiqueta, 'select').nth(i).select_option(valor)
        siguiente(4)
        # Esperar la respuesta de requisitos posterior al cambio de documentación.
        radio = card.locator('input[name=documentacion]').nth(1)
        if not radio.is_checked():
            radio.check()
        rows = card.locator('.doc-row')
        rows.first.wait_for(state='visible', timeout=10000)
        if card.get_by_text('No se pudieron consultar los requisitos:', exact=False).count():
            raise RuntimeError('No fue posible consultar requisitos documentales.')
        resultado['documentos_ui'] = rows.all_inner_texts()
        cargados = []
        for i in range(rows.count()):
            row = rows.nth(i)
            texto = row.inner_text()
            if 'Obligatorio' not in texto:
                continue
            pdf = carpeta / f'{programa}_{i+1:02d}_DOCUMENTO_FICTICIO_SIN_VALIDEZ.pdf'
            pdf_ficticio(pdf)
            row.locator('input[type=file]').set_input_files(str(pdf))
            cargados.append(texto)
        if not cargados:
            raise RuntimeError('No hay requisitos obligatorios visibles; revisar respuesta del sistema.')
        resultado['documentos_cargados_ui'] = cargados
        siguiente(5)
        for box in card.locator('.declaration-list input[type=checkbox]').all():
            box.check()
        siguiente(6)
        captura(7)
        resumen = card.locator('.review-grid').inner_text()
        resultado['resumen'] = resumen
        for valor in (predio, config['municipio'], CASOS[config['tipo']]['tipo'], conv['titulo']):
            self.registro(page, resultado, 'Resumen: '+valor, 'PASS' if valor in resumen else 'FAIL', valor, 'Presente' if valor in resumen else 'Ausente', 'sistema')
        if any(x['estado'] in ('FAIL','BLOCKED') for x in resultado['resultados']):
            raise RuntimeError('Validaciones fallidas; no se autoriza persistir.')
        print('\nREVISIÓN MANUAL: verifica concepto, superficie y documentación ficticia. No se enviará automáticamente.', flush=True)
        self.persistir_y_enviar(page, card, config, carpeta, resultado, conv, predio, permiso)


class SolicitudAutomation:
    def __init__(self) -> None:
        self.flujo = FlujoMultiprograma()

    def configuracion(self) -> Configuracion:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--programa', type=str.upper, choices=PROGRAMAS, default='CC')
        parser.add_argument('--convocatoria-id', type=int)
        parser.add_argument('--escenario')
        parser.add_argument('--tipo', choices=TIPOS)
        parser.add_argument('--municipio')
        parser.add_argument('--superficie-ha', type=float, help='Superficie sintética; CC conserva sus escenarios originales')
        parser.add_argument('--accion', choices=['revisar','guardar','enviar'], default='revisar', help='Objetivo; las escrituras siempre se confirman manualmente')
        args = parser.parse_args()
        programa = self.programa = args.programa
        if args.convocatoria_id is not None and args.convocatoria_id <= 0:
            parser.error('--convocatoria-id debe ser positivo')
        if programa == 'CC' and args.superficie_ha is not None:
            parser.error('CC conserva la superficie definida por su escenario.')
        escenarios = escenarios_programa(programa)
        if args.escenario:
            if args.escenario not in escenarios:
                parser.error('Escenario incompatible. Opciones: '+', '.join(escenarios))
            tipo_escenario = escenarios[args.escenario]
            tipo = args.tipo or tipo_escenario or 'propietario'
            if tipo_escenario and tipo != tipo_escenario:
                parser.error('El tipo no corresponde al escenario.')
            codigo = args.escenario
        else:
            tipo = args.tipo
            if tipo is None:
                if programa == 'CC':
                    tipo = elegir_caso()
                else:
                    print(f'\n--- {programa}: TIPO DE SOLICITANTE ---')
                    for i, opcion in enumerate(TIPOS, 1):
                        print(f'{i}. {opcion}')
                    try:
                        n = int(input('Selecciona el caso (0 cancela): ').strip())
                    except (ValueError, EOFError, KeyboardInterrupt):
                        raise ValueError('Selección cancelada o inválida.') from None
                    if not 1 <= n <= len(TIPOS):
                        raise ValueError('Selección cancelada o fuera de rango.')
                    tipo = TIPOS[n-1]
            if tipo is None:
                raise ValueError('Selección cancelada.')
            codigo = next(k for k,t in escenarios.items() if t == tipo)
        self.superficie = args.superficie_ha if args.superficie_ha is not None else SUPERFICIES.get(programa, 2.0)
        if not math.isfinite(self.superficie) or self.superficie <= 0:
            parser.error('--superficie-ha debe ser positivo y finito')
        cuenta_programa = next(c for c in CUENTAS_POR_PROGRAMA[programa] if c.tipo == tipo)
        selector = SelectorSolicitantes()
        cuenta = next((c for c in selector.listar(programa) if c.correo.lower() == cuenta_programa.correo.lower()), None)
        if cuenta is None:
            raise ValueError(f'Falta cuenta activa {cuenta_programa.correo}. Ejecuta uv run python -m areas.administracion_usuarios --programa {programa}.')
        municipio = args.municipio or ('Toluca' if programa == 'CC' else MUNICIPIOS[tipo])
        print(f'[CUENTA {programa}] {cuenta.correo} ({cuenta_programa.nombre})', flush=True)
        return Configuracion(correo=cuenta.correo, password=selector.password(cuenta), tipo=tipo,
                             grupos=['7'], municipio=municipio, escenario=codigo,
                             convocatoria_id=args.convocatoria_id, accion=args.accion, programa=programa)

    def run(self) -> None:
        logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
        try:
            config = self.configuracion()
        except (ValueError, RuntimeError) as exc:
            programa = getattr(self, 'programa', 'CC')
            destino = os.environ.get(f'{programa}_FLUJO_SOLICITUD_RESULTADO')
            if destino:
                Path(destino).write_text(json.dumps({'programa': programa, 'estado_final': 'BLOCKED', 'detalle': str(exc)}, ensure_ascii=False, indent=2), encoding='utf-8')
            raise SystemExit(str(exc)) from exc
        carpeta = ROOT / 'evidencias' / config.programa / 'integral' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        carpeta.mkdir(parents=True, exist_ok=False)
        resultado = asdict(Evidencia(config.escenario, config.tipo, config.municipio, programa=config.programa))
        resultado['convocatoria_id'] = config.convocatoria_id
        page = None
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch(headless=False)
                try:
                    page = browser.new_page(viewport={'width':1440,'height':1100})
                    parametros = asdict(config)
                    if config.programa != 'CC':
                        parametros['superficie_ha'] = self.superficie
                    self.flujo.ejecutar(page, parametros, carpeta, resultado)
                except Exception as exc:
                    logger.error('Ejecución bloqueada: %s', exc)
                    resultado['errores_playwright'].append(str(exc))
                    self.flujo.registro(page, resultado, 'Ejecución', 'BLOCKED', 'Completar etapas', str(exc), 'automatización o sistema por investigar')
                    if page and not page.is_closed():
                        try:
                            path = carpeta / 'error.png'
                            page.screenshot(path=str(path), full_page=True)
                            resultado['capturas'].append(str(path))
                        except Exception:
                            logger.exception('No se pudo capturar la pantalla')
                finally:
                    browser.close()
        except Exception as exc:
            self.flujo.registro(page, resultado, 'Navegador', 'BLOCKED', 'Chromium visible', str(exc), 'entorno')
        finally:
            config.password = ''
            encontradas = resultado.get('solicitudes_encontradas', [])
            if len(encontradas) == 1:
                resultado['estado_final'] = encontradas[0].get('estado')
            elif any(x['estado'] in ('BLOCKED','FAIL') for x in resultado['resultados']):
                resultado['estado_final'] = 'BLOCKED'
            contenido = json.dumps(resultado, ensure_ascii=False, indent=2)
            (carpeta / 'resultado.json').write_text(contenido, encoding='utf-8')
            destino = os.environ.get(f'{config.programa}_FLUJO_SOLICITUD_RESULTADO')
            if destino:
                Path(destino).write_text(contenido, encoding='utf-8')
            print(f'Evidencia: {carpeta}')
        if any(x['estado'] in ('BLOCKED','FAIL') for x in resultado['resultados']):
            raise SystemExit(1)
        if config.accion == 'enviar' and (resultado.get('estado_final') != 'enviada' or not resultado.get('prefolio')):
            raise SystemExit('No se confirmó el envío con prefolio; revisa resultado.json antes de repetir.')
        if config.accion == 'guardar' and resultado.get('estado_final') not in ('borrador','enviada'):
            raise SystemExit('No se confirmó el guardado; revisa resultado.json antes de repetir.')


if __name__ == '__main__':
    SolicitudAutomation().run()
