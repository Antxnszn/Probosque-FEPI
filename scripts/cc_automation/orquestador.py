"""Ejecución secuencial y extensible de las áreas de prueba CC."""
import argparse
import json
import os
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Callable
from cc_automation.comun.modelos import ROOT

@dataclass(frozen=True)
class Etapa:
    nombre: str
    script: str
    variable_resultado: str
    argumentos: Callable[[dict], list[str]]
    validar: Callable[[dict, dict], tuple[bool, str]]

class FlujoIntegral:
    def __init__(self) -> None:
        self.carpeta = ROOT / 'evidencias' / 'CC' / 'flujo_integral' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.contexto: dict = {}
        self.reporte: dict = {'etapas': [], 'estado': 'NOT_VERIFIED'}
        self.etapas = [
            Etapa('Convocatorias', 'areas.convocatorias', 'CC_FLUJO_CONVOCATORIA_RESULTADO', lambda c: [], self.validar_convocatoria),
            Etapa('Solicitante', 'areas.solicitante', 'CC_FLUJO_SOLICITUD_RESULTADO', lambda c: ['--convocatoria-id', str(c['convocatoria_id'])] if c.get('convocatoria_id') else [], self.validar_solicitud),
            Etapa('Delegación Regional', 'areas.delegacion_regional', 'CC_FLUJO_DELEGACION_RESULTADO', lambda c: ['--id', str(c['solicitud_id'])] if c.get('solicitud_id') else [], self.validar_delegacion),
            Etapa('Área Técnica', 'areas.area_tecnica', 'CC_FLUJO_TECNICA_RESULTADO', lambda c: ['--id', str(c['solicitud_id'])] if c.get('solicitud_id') else [], self.validar_tecnica),
            Etapa('Comité', 'areas.comite', 'CC_FLUJO_COMITE_RESULTADO', lambda c: ['--id', str(c['solicitud_id'])] if c.get('solicitud_id') else [], self.validar_comite),
            Etapa('Contrato', 'areas.contrato', 'CC_FLUJO_CONTRATO_RESULTADO', lambda c: ['--id', str(c['solicitud_id'])] if c.get('solicitud_id') else [], self.validar_contrato),
            Etapa('Seguimiento', 'areas.seguimiento', 'CC_FLUJO_SEGUIMIENTO_RESULTADO', lambda c: ['--id', str(c['solicitud_id'])] if c.get('solicitud_id') else [], self.validar_seguimiento),
            Etapa('Gestión Documental', 'areas.gestion_documental', 'CC_FLUJO_DOCUMENTAL_RESULTADO', lambda c: ['--id', str(c['solicitud_id'])] if c.get('solicitud_id') else [], self.validar_documental),
            Etapa('UIPPE', 'areas.uippe', 'CC_FLUJO_UIPPE_RESULTADO', lambda c: ['--id', str(c['solicitud_id'])] if c.get('solicitud_id') else [], self.validar_uippe),
        ]

    @staticmethod
    def validar_convocatoria(resultado: dict, contexto: dict) -> tuple[bool, str]:
        fila = resultado.get('convocatoria') or {}
        if resultado.get('estado') != 'LISTA' or not fila.get('id'):
            return False, resultado.get('detalle') or 'No hay convocatoria CC abierta y confirmada.'
        contexto['convocatoria_id'] = fila['id']
        return True, f"Convocatoria {fila['id']} abierta."

    @staticmethod
    def validar_solicitud(resultado: dict, contexto: dict) -> tuple[bool, str]:
        solicitud = resultado.get('solicitud_id')
        if resultado.get('estado_final') == 'CANCELADO':
            return False, resultado.get('detalle') or 'Selección de solicitante cancelada.'
        if resultado.get('estado_final') != 'enviada' or not solicitud or not resultado.get('prefolio'):
            return False, 'La solicitud no fue enviada y confirmada con prefolio; no se abrirá otro expediente.'
        if contexto.get('convocatoria_id') and resultado.get('convocatoria_id') != contexto['convocatoria_id']:
            return False, 'La solicitud no corresponde a la convocatoria seleccionada.'
        if contexto.get('solicitud_id') and contexto['solicitud_id'] != solicitud:
            return False, 'La solicitud enviada no coincide con el expediente indicado para las áreas siguientes.'
        contexto['convocatoria_id'] = resultado.get('convocatoria_id')
        contexto['solicitud_id'] = solicitud
        contexto['prefolio'] = resultado['prefolio']
        return True, f"Solicitud {solicitud} enviada con prefolio {resultado['prefolio']}."

    @staticmethod
    def validar_delegacion(resultado: dict, contexto: dict) -> tuple[bool, str]:
        identificador = resultado.get('solicitud_id')
        if not contexto.get('solicitud_id') and identificador:
            contexto['solicitud_id'] = identificador
        if not identificador or identificador != contexto.get('solicitud_id'):
            return False, 'Delegación no abrió la misma solicitud.'
        bloqueos = [x for x in resultado.get('resultados', []) if x.get('estado') in ('FAIL', 'BLOCKED')]
        if bloqueos:
            return False, '; '.join(x.get('detalle', '') for x in bloqueos)
        if resultado.get('estado_final') == 'recibida' and resultado.get('persistencia_verificada') is True:
            return True, 'Recepción de Delegación confirmada en el mismo expediente.'
        return False, 'Revisión de Delegación preparada en pantalla; no hay recepción guardada confirmada.'

    @staticmethod
    def validar_tecnica(resultado: dict, contexto: dict) -> tuple[bool, str]:
        identificador = resultado.get('solicitud_id')
        if not contexto.get('solicitud_id') and identificador:
            contexto['solicitud_id'] = identificador
        if not identificador or identificador != contexto.get('solicitud_id'):
            return False, 'Área Técnica no abrió la misma solicitud.'
        if resultado.get('persistencia_verificada') is True and resultado.get('dictamen_tecnico') in ('factible', 'no_factible'):
            return True, 'Dictamen técnico confirmado en el mismo expediente.'
        return False, 'Captura técnica preparada; dictamen no registrado ni verificado.'

    @staticmethod
    def validar_comite(resultado: dict, contexto: dict) -> tuple[bool, str]:
        identificador = resultado.get('solicitud_id')
        if not contexto.get('solicitud_id') and identificador:
            contexto['solicitud_id'] = identificador
        if not identificador or identificador != contexto.get('solicitud_id'):
            return False, 'Comité no abrió la misma solicitud.'
        resolucion = resultado.get('resolucion') or {}
        if resultado.get('persistencia_verificada') is True and resolucion.get('resultado') == 'aprobada':
            return True, 'Resolución de Comité aprobada confirmada en el expediente.'
        return False, 'Resolución de Comité preparada; registro no confirmado.'

    @staticmethod
    def validar_contrato(resultado: dict, contexto: dict) -> tuple[bool, str]:
        identificador = resultado.get('solicitud_id')
        if not contexto.get('solicitud_id') and identificador:
            contexto['solicitud_id'] = identificador
        if not identificador or identificador != contexto.get('solicitud_id'):
            return False, 'Contrato no abrió la misma solicitud.'
        if resultado.get('persistencia_verificada') is True and resultado.get('formalizado') is True:
            return True, 'Contrato formalizado confirmado en el mismo expediente.'
        if resultado.get('persistencia_verificada') is True:
            return False, 'Contrato guardado sin formalizar; falta completar formalización.'
        return False, 'Contrato preparado; guardado y formalización no confirmados.'

    @staticmethod
    def validar_seguimiento(resultado: dict, contexto: dict) -> tuple[bool, str]:
        identificador = resultado.get('solicitud_id')
        if not contexto.get('solicitud_id') and identificador:
            contexto['solicitud_id'] = identificador
        if not identificador or identificador != contexto.get('solicitud_id'):
            return False, 'Seguimiento no abrió la misma solicitud.'
        cierre = resultado.get('cierre_final') or {}
        if resultado.get('persistencia_verificada') is True and cierre.get('tipo'):
            return True, 'Resultado de seguimiento confirmado en el mismo expediente.'
        return False, 'Seguimiento preparado; no hay resultado final confirmado.'

    @staticmethod
    def validar_documental(resultado: dict, contexto: dict) -> tuple[bool, str]:
        identificador = resultado.get('solicitud_id')
        if not contexto.get('solicitud_id') and identificador:
            contexto['solicitud_id'] = identificador
        if not identificador or identificador != contexto.get('solicitud_id'):
            return False, 'Gestión Documental no abrió la misma solicitud.'
        archivos = resultado.get('archivos') or []
        if {a.get('clave') for a in archivos} == {'pagos', 'predio', 'administrativo'}:
            return True, 'Los tres expedientes de cierre se abrieron y verificaron.'
        return False, 'Falta verificar uno o más expedientes del cierre.'

    @staticmethod
    def validar_uippe(resultado: dict, contexto: dict) -> tuple[bool, str]:
        indicadores = any(item.get('etapa') == 'Indicadores CC' and item.get('estado') == 'PASS' for item in resultado.get('resultados', []))
        if not indicadores:
            return False, 'No se verificaron los indicadores de CC.'
        valido, detalle = FlujoIntegral.validar_documental(resultado, contexto)
        return (True, 'Indicadores y expedientes de cierre verificados.') if valido else (False, f'Indicadores verificados; {detalle}')

    def seleccionar_etapas(self, valor: str | None) -> list[int]:
        if valor is None:
            print('\nSelecciona las áreas a probar; se ejecutarán en este orden:')
            for numero, etapa in enumerate(self.etapas, 1):
                print(f'{numero}. {etapa.nombre}')
            valor = input('Números separados por comas (Enter = todas; 0 = cancelar): ').strip()
        if valor == '0': return []
        if not valor: return list(range(1, len(self.etapas) + 1))
        try:
            elegidas = {int(parte.strip()) for parte in valor.split(',')}
        except ValueError:
            raise ValueError('Usa números de áreas separados por comas.') from None
        if not elegidas or any(n < 1 or n > len(self.etapas) for n in elegidas):
            raise ValueError(f'Los números deben estar entre 1 y {len(self.etapas)}.')
        return sorted(elegidas)

    def run(self) -> None:
        parser = argparse.ArgumentParser(description='Ejecuta las áreas seleccionadas en su secuencia habitual.')
        parser.add_argument('--etapas', help='Números de áreas separados por comas; se respeta el orden del flujo')
        parser.add_argument('--solicitud-id', type=int, help='Expediente ficticio existente para las áreas posteriores')
        args = parser.parse_args()
        if args.solicitud_id is not None and args.solicitud_id <= 0:
            parser.error('--solicitud-id debe ser un número positivo')
        try:
            seleccion = self.seleccionar_etapas(args.etapas)
        except (ValueError, EOFError, KeyboardInterrupt) as exc:
            raise SystemExit(str(exc) or 'Selección cancelada.') from exc
        if not seleccion:
            print('Ejecución cancelada.')
            return
        if args.solicitud_id:
            self.contexto['solicitud_id'] = args.solicitud_id
        self.reporte['seleccion'] = [self.etapas[n - 1].nombre for n in seleccion]
        self.carpeta.mkdir(parents=True)
        try:
            for numero in seleccion:
                etapa = self.etapas[numero - 1]
                print(f'\n=== {numero}. {etapa.nombre} ===', flush=True)
                if etapa.nombre in ('Delegación Regional', 'Área Técnica', 'Comité', 'Contrato', 'Seguimiento', 'Gestión Documental', 'UIPPE') and not self.contexto.get('solicitud_id'):
                    print('[INFO] Sin expediente del flujo: el área buscará un expediente ficticio local compatible.', flush=True)
                resultado_path = self.carpeta / f'{numero:02d}_{etapa.variable_resultado.lower()}.json'
                entorno = os.environ.copy()
                entorno[etapa.variable_resultado] = str(resultado_path)
                try:
                    proceso = subprocess.run(['uv', 'run', '--directory', str(ROOT), '-m', etapa.script, *etapa.argumentos(self.contexto)], cwd=ROOT, env=entorno, check=False)
                except KeyboardInterrupt:
                    self.reporte['etapas'].append({'nombre': etapa.nombre, 'estado': 'CANCELADO', 'detalle': 'Prueba interrumpida; se continuará con la siguiente etapa seleccionada.'})
                    print('\n[CANCELADO] Se continuará con la siguiente etapa seleccionada.', flush=True)
                    continue
                if not resultado_path.is_file():
                    self.reporte['etapas'].append({'nombre': etapa.nombre, 'estado': 'BLOCKED', 'detalle': f'La etapa terminó sin resultado verificable (código {proceso.returncode}).'})
                    print(f'[BLOCKED] No se recibió un resultado verificable (código {proceso.returncode}).', flush=True)
                    continue
                resultado = json.loads(resultado_path.read_text(encoding='utf-8'))
                valido, detalle = etapa.validar(resultado, self.contexto)
                estado = 'PASS' if valido and proceso.returncode == 0 else 'BLOCKED'
                self.reporte['etapas'].append({'nombre': etapa.nombre, 'estado': estado, 'detalle': detalle, 'resultado': str(resultado_path), 'codigo': proceso.returncode})
                print(f'[{estado}] {detalle}', flush=True)
            self.reporte['estado'] = 'PASS' if all(e['estado'] == 'PASS' for e in self.reporte['etapas']) else 'BLOCKED'
        except (OSError, ValueError, KeyboardInterrupt) as exc:
            self.reporte['estado'] = 'BLOCKED'
            self.reporte['error'] = str(exc) or 'Ejecución interrumpida.'
        finally:
            self.reporte['contexto'] = self.contexto
            (self.carpeta / 'resultado.json').write_text(json.dumps(self.reporte, ensure_ascii=False, indent=2), encoding='utf-8')
            print(f"\nResultado {self.reporte['estado']}. Evidencia: {self.carpeta}", flush=True)
        if self.reporte['estado'] != 'PASS': raise SystemExit(1)
