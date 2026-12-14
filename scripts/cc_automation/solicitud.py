"""Orquestación interactiva de la prueba local de solicitudes."""
import argparse
import json
import logging
import os
from pathlib import Path
from dataclasses import asdict
from datetime import datetime
from playwright.sync_api import sync_playwright
from cc_automation.datos import CredencialesPrueba
from cc_automation.flujo import FlujoCC
from cc_automation.modelos import Configuracion, Evidencia, ESCENARIOS, ROOT
from cc_automation.cuentas import SelectorSolicitantes
from cc_automation.cuentas_programa import CUENTAS_CC
from cc_automation.registro_solicitante import elegir_caso

logger = logging.getLogger(__name__)

class SolicitudAutomation:
    def __init__(self) -> None:
        self.flujo = FlujoCC()

    def configuracion(self) -> Configuracion:
        parser = argparse.ArgumentParser(description='Prueba automática de Capturando Carbono en localhost.')
        parser.add_argument('--convocatoria-id', type=int)
        parser.add_argument('--escenario', choices=[e.codigo for e in ESCENARIOS])
        parser.add_argument('--tipo', choices=['propietario','poseedor','otro','sociedad','nucleo_agrario'])
        parser.add_argument('--municipio', default='Toluca')
        parser.add_argument('--accion', choices=['revisar','guardar','enviar'], default='revisar')
        args = parser.parse_args()
        if args.escenario:
            escenario = next(e for e in ESCENARIOS if e.codigo == args.escenario)
            tipo = args.tipo or escenario.tipo or 'propietario'
            if escenario.tipo and escenario.tipo != tipo:
                raise ValueError('El tipo no corresponde al escenario elegido.')
        else:
            tipo = args.tipo or elegir_caso()
            if tipo is None:
                raise ValueError('Selección del tipo cancelada.')
            escenario = next(e for e in ESCENARIOS if e.tipo == tipo)
        cuenta_programa = next(c for c in CUENTAS_CC if c.tipo == tipo)
        selector = SelectorSolicitantes()
        cuenta = next((c for c in selector.listar() if c.correo.lower() == cuenta_programa.correo), None)
        if cuenta is None:
            raise ValueError(f'Falta la cuenta activa {cuenta_programa.correo}. Ejecuta uv run -m areas.administracion_usuarios --solo-cc.')
        correo, password = cuenta.correo, selector.password(cuenta)
        print(f'[CUENTA CC] {correo} ({cuenta_programa.nombre})', flush=True)
        return Configuracion(correo, password, tipo, ['7'], args.municipio, escenario.codigo, '', args.convocatoria_id, args.accion)

    def run(self) -> None:
        logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
        try: config=self.configuracion()
        except ValueError as exc:
            destino_flujo = os.environ.get('CC_FLUJO_SOLICITUD_RESULTADO')
            if destino_flujo:
                Path(destino_flujo).write_text(json.dumps({'estado_final':'CANCELADO','detalle':str(exc)}, ensure_ascii=False, indent=2), encoding='utf-8')
            raise SystemExit(str(exc)) from exc
        if config is None: return
        carpeta=ROOT/'evidencias'/'CC'/'integral'/datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        carpeta.mkdir(parents=True)
        resultado=asdict(Evidencia(config.escenario,config.tipo,config.municipio)); page=None
        try:
            with sync_playwright() as p:
                browser=p.chromium.launch(headless=False)
                try:
                    page=browser.new_page(viewport={'width':1440,'height':1100})
                    self.flujo.ejecutar(page,asdict(config),carpeta,resultado)
                except Exception as exc:
                    logger.error('Ejecución bloqueada: %s',exc)
                    resultado['errores_playwright'].append(str(exc))
                    self.flujo.registro(page,resultado,'Ejecución','BLOCKED','Completar etapas',str(exc),'automatización o sistema por investigar')
                    if page:
                        try:
                            path=carpeta/'error.png'; page.screenshot(path=str(path),full_page=True); resultado['capturas'].append(str(path))
                        except Exception: logger.exception('No se pudo capturar la pantalla')
                finally: browser.close()
        except Exception as exc:
            self.flujo.registro(page,resultado,'Navegador','BLOCKED','Chromium visible',str(exc),'entorno')
        finally:
            config.password=''
            encontradas=resultado.get('solicitudes_encontradas',[])
            if len(encontradas)==1: resultado['estado_final']=encontradas[0].get('estado')
            (carpeta/'resultado.json').write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf-8')
            destino_flujo = os.environ.get('CC_FLUJO_SOLICITUD_RESULTADO')
            if destino_flujo:
                Path(destino_flujo).write_text(json.dumps(resultado,ensure_ascii=False,indent=2),encoding='utf-8')
            print(f'Evidencia: {carpeta}')
        if any(x['estado'] in ('BLOCKED','FAIL') for x in resultado['resultados']): raise SystemExit(1)
