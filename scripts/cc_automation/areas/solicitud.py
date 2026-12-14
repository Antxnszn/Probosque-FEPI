"""Orquestación interactiva local de solicitudes CC y PSA."""
import argparse
import json
import logging
import math
import os
from pathlib import Path
from dataclasses import asdict
from datetime import datetime

from playwright.sync_api import sync_playwright
from cc_automation.comun.flujo import FlujoSolicitud
from cc_automation.comun.modelos import Configuracion, Evidencia, ESCENARIOS, ROOT
from cc_automation.comun.cuentas import SelectorSolicitantes
from cc_automation.comun.cuentas_programa import CUENTAS_POR_PROGRAMA
from cc_automation.comun.registro_solicitante import elegir_caso

logger = logging.getLogger(__name__)

TIPOS = ('propietario', 'poseedor', 'otro', 'sociedad', 'nucleo_agrario')
MUNICIPIOS_PSA = dict(zip(TIPOS, ('Almoloya de Juárez', 'Calimaya', 'Temoaya', 'Isidro Fabela', 'Jilotzingo')))


class SolicitudAutomation:
    def __init__(self) -> None:
        self.flujo = FlujoSolicitud()

    def configuracion(self) -> Configuracion:
        parser = argparse.ArgumentParser(description='Pruebas locales de solicitudes CC y PSA.')
        parser.add_argument('--programa', type=str.upper, choices=('CC', 'PSA'), default='CC')
        parser.add_argument('--convocatoria-id', type=int)
        parser.add_argument('--escenario')
        parser.add_argument('--tipo', choices=TIPOS)
        parser.add_argument('--municipio')
        parser.add_argument('--superficie-ha', type=float, help='Superficie sintética PSA; por defecto 30 ha')
        parser.add_argument('--accion', choices=['revisar', 'guardar', 'enviar'], default='revisar', help='Objetivo de prueba; la escritura siempre se confirma manualmente')
        args = parser.parse_args()
        programa = args.programa
        self.programa = programa
        if args.convocatoria_id is not None and args.convocatoria_id <= 0:
            parser.error('--convocatoria-id debe ser positivo')
        if programa == 'CC':
            if args.superficie_ha is not None:
                parser.error('--superficie-ha solo está implementado para PSA')
            escenarios = {e.codigo: e.tipo for e in ESCENARIOS}
        else:
            escenarios = {f'PSA-TEST-{i:02d}': tipo for i, tipo in enumerate(TIPOS, 1)}
        if args.escenario:
            if args.escenario not in escenarios:
                parser.error('Escenario incompatible con el programa. Opciones: ' + ', '.join(escenarios))
            tipo_escenario = escenarios[args.escenario]
            tipo = args.tipo or tipo_escenario or 'propietario'
            if tipo_escenario and tipo != tipo_escenario:
                parser.error('El tipo no corresponde al escenario elegido.')
            codigo = args.escenario
        else:
            tipo = args.tipo
            if tipo is None:
                if programa == 'CC':
                    tipo = elegir_caso()
                else:
                    print('\n--- PSA: TIPO DE SOLICITANTE ---')
                    for i, opcion in enumerate(TIPOS, 1):
                        print(f'{i}. {opcion}')
                    print('0. Cancelar')
                    try:
                        n = int(input('Selecciona el caso: ').strip())
                    except (ValueError, EOFError, KeyboardInterrupt):
                        raise ValueError('Selección cancelada o inválida.') from None
                    if n == 0:
                        raise ValueError('Selección cancelada.')
                    if not 1 <= n <= len(TIPOS):
                        raise ValueError('Selección fuera de rango.')
                    tipo = TIPOS[n - 1]
            if tipo is None:
                raise ValueError('Selección del tipo cancelada.')
            codigo = next(k for k, t in escenarios.items() if t == tipo)
        cuenta_programa = next(c for c in CUENTAS_POR_PROGRAMA[programa] if c.tipo == tipo)
        selector = SelectorSolicitantes()
        cuenta = next((c for c in selector.listar(programa) if c.correo.lower() == cuenta_programa.correo.lower()), None)
        if cuenta is None:
            raise ValueError(f'Falta la cuenta activa {cuenta_programa.correo}. Ejecuta python -m cc_automation.areas.usuarios --programa {programa}.')
        superficie = args.superficie_ha if args.superficie_ha is not None else 30.0
        if not math.isfinite(superficie) or superficie <= 0:
            parser.error('--superficie-ha debe ser un número positivo y finito')
        self.superficie_psa = superficie
        self.programa = programa
        municipio = args.municipio or (MUNICIPIOS_PSA[tipo] if programa == 'PSA' else 'Toluca')
        print(f'[CUENTA {programa}] {cuenta.correo} ({cuenta_programa.nombre})', flush=True)
        return Configuracion(correo=cuenta.correo, password=selector.password(cuenta), tipo=tipo,
                             grupos=['7'], municipio=municipio, escenario=codigo,
                             convocatoria_id=args.convocatoria_id, accion=args.accion, programa=programa)

    def run(self) -> None:
        logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
        try:
            config = self.configuracion()
        except ValueError as exc:
            programa = getattr(self, 'programa', 'CC')
            destino = os.environ.get(f'{programa}_FLUJO_SOLICITUD_RESULTADO')
            if destino:
                Path(destino).write_text(json.dumps({'programa': programa, 'estado_final': 'CANCELADO', 'detalle': str(exc)}, ensure_ascii=False, indent=2), encoding='utf-8')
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
                    page = browser.new_page(viewport={'width': 1440, 'height': 1100})
                    parametros = asdict(config)
                    if config.programa == 'PSA':
                        parametros['superficie_ha'] = self.superficie_psa
                    self.flujo.ejecutar(page, parametros, carpeta, resultado)
                except Exception as exc:
                    logger.error('Ejecución bloqueada: %s', exc)
                    resultado['errores_playwright'].append(str(exc))
                    self.flujo.registro(page, resultado, 'Ejecución', 'BLOCKED', 'Completar etapas', str(exc), 'automatización o sistema por investigar')
                    if page:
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
            contenido = json.dumps(resultado, ensure_ascii=False, indent=2)
            (carpeta / 'resultado.json').write_text(contenido, encoding='utf-8')
            destino = os.environ.get(f'{config.programa}_FLUJO_SOLICITUD_RESULTADO')
            if destino:
                Path(destino).write_text(contenido, encoding='utf-8')
            print(f'Evidencia: {carpeta}')
        if any(x['estado'] in ('BLOCKED', 'FAIL') for x in resultado['resultados']):
            raise SystemExit(1)
        if config.accion == 'enviar' and (resultado.get('estado_final') != 'enviada' or not resultado.get('prefolio')):
            raise SystemExit('No se confirmó el envío con prefolio; revisa resultado.json antes de repetir.')
        if config.accion == 'guardar' and resultado.get('estado_final') not in ('borrador', 'enviada'):
            raise SystemExit('No se confirmó el guardado; revisa resultado.json antes de repetir.')
