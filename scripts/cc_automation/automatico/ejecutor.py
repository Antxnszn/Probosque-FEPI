"""Validación multiprograma y evaluación headless de expedientes base existentes."""
import ast
import csv
import importlib.util
import json
import math
import os
import re
import signal
import subprocess
import sys
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path
from time import monotonic
from urllib.parse import urlparse
from urllib.request import HTTPRedirectHandler, Request, build_opener

from cc_automation.comun.cuentas_programa import PROGRAMAS
from cc_automation.comun.modelos import BASE, ROOT

EVALUACION = {'Unidad Jurídica': 'juridica', 'Área Técnica': 'tecnica', 'Comité': 'comite'}


@dataclass(frozen=True)
class Stage:
    nombre: str
    modulo: str | None


STAGES = (
    Stage('Usuarios', 'areas.administracion_usuarios'),
    Stage('Convocatorias', 'areas.convocatorias'),
    Stage('Solicitante', 'areas.solicitante'),
    Stage('Delegación: recepción', 'areas.delegacion_regional'),
    Stage('Delegación: visita', 'areas.delegacion_regional'),
    Stage('Delegación: informe', 'areas.delegacion_regional'),
    Stage('Unidad Jurídica', 'areas.unidad_juridica'),
    Stage('Área Técnica', 'areas.area_tecnica'),
    Stage('Comité', 'areas.comite'),
    Stage('Publicación de listas', None),
    Stage('Adhesión', 'areas.contrato'),
    Stage('Contrato', 'areas.contrato'),
    Stage('Informe final del beneficiario', None),
    Stage('Seguimiento', 'areas.seguimiento'),
    Stage('Cierre', 'areas.seguimiento'),
    Stage('Gestión Documental', 'areas.gestion_documental'),
    Stage('UIPPE: indicadores', 'areas.uippe'),
    Stage('UIPPE: expedientes', 'areas.uippe'),
    Stage('Fiduciaria', 'areas.fiduciaria'),
    Stage('Órgano de Control', 'areas.organo_control'),
)


@dataclass
class Result:
    programa: str
    etapa: str
    estado: str
    detalle: str
    duracion_segundos: float = 0.0
    escenario: str = ''
    expediente: str = ''
    evidencia: str = ''
    origen: str = 'automatizacion'
    http: list | None = None


def select_programs(programa: str | None, excluded: list[str]) -> list[str]:
    invalid = set(excluded) - set(PROGRAMAS)
    if invalid:
        raise ValueError('Programa excluido desconocido: ' + ', '.join(sorted(invalid)))
    if programa is not None and programa not in PROGRAMAS:
        raise ValueError('Programa desconocido.')
    chosen = [programa] if programa else list(PROGRAMAS)
    selected = [item for item in chosen if item not in excluded]
    if not selected:
        raise ValueError('No quedan programas para ejecutar.')
    return selected


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def local_service(timeout: float) -> tuple[bool, str]:
    base = urlparse(BASE)
    if base.scheme != 'http' or base.hostname not in ('localhost', '127.0.0.1', '::1'):
        return False, 'La configuración no apunta a una instancia local.'
    try:
        with build_opener(NoRedirect).open(Request(BASE + '/tramite', method='GET'), timeout=timeout) as response:
            return response.status == 200, f'HTTP {response.status}'
    except Exception as exc:
        return False, f'Servicio no disponible ({type(exc).__name__}).'


class AutomaticRunner:
    """Never invoke an interactive or write-capable module without an adapter."""
    def __init__(self, programas: list[str], validation_only: bool, timeout: float = 30, root: Path = ROOT):
        if not math.isfinite(timeout) or timeout <= 0:
            raise ValueError('El tiempo máximo debe ser positivo.')
        self.programas = programas
        self.validation_only = validation_only
        self.timeout = timeout
        self.root = root
        self.folder = root / 'evidencias' / 'automatico' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.results: list[Result] = []
        self.scenario_checks: dict[str, dict | None] = {}
        self.started = monotonic()

    def command(self, args: list[str]) -> tuple[str, str]:
        env = os.environ.copy()
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        try:
            process = subprocess.Popen(args, cwd=self.root, env=env, stdin=subprocess.DEVNULL,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                       start_new_session=True)
            stdout, _ = process.communicate(timeout=self.timeout)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            try:
                process.communicate(timeout=2)
            except subprocess.TimeoutExpired:
                if process.stdout:
                    process.stdout.close()
                if process.stderr:
                    process.stderr.close()
                process.wait(timeout=2)
            return 'BLOCKED', 'Tiempo máximo agotado.'
        except OSError as exc:
            return 'BLOCKED', f'No se pudo iniciar el proceso ({type(exc).__name__}).'
        if process.returncode:
            return 'BLOCKED', f'Proceso terminó con código {process.returncode}.'
        return 'PASS', stdout

    def dependencies(self) -> tuple[bool, str]:
        missing = [name for name in ('playwright', 'pypdf') if importlib.util.find_spec(name) is None]
        if missing:
            return False, 'Dependencias no disponibles: ' + ', '.join(missing)
        try:
            for directory in ('cc_automation', 'areas'):
                for path in (self.root / directory).rglob('*.py'):
                    ast.parse(path.read_text(encoding='utf-8'), filename=str(path))
            ast.parse((self.root / 'flujo_integral.py').read_text(encoding='utf-8'))
        except (OSError, SyntaxError, UnicodeError) as exc:
            return False, f'No se pudo validar la sintaxis ({type(exc).__name__}).'
        return True, 'Sintaxis y dependencias principales comprobadas.'

    def account_counts(self) -> dict[str, int] | None:
        code = ("import json; from cc_automation.areas.usuarios import get_existing_users, cuenta_valida; "
                "from cc_automation.comun.cuentas_programa import CUENTAS_POR_PROGRAMA; "
                "u=get_existing_users(); print(json.dumps({p:sum(cuenta_valida(u.get(('solicitante',c.correo))) "
                "for c in cs) for p,cs in CUENTAS_POR_PROGRAMA.items()}))")
        state, output = self.command([sys.executable, '-c', code])
        if state != 'PASS':
            return None
        try:
            data = json.loads(output)
            return data if isinstance(data, dict) else None
        except ValueError:
            return None

    def inspect_module(self, stage: Stage, programa: str) -> tuple[str, str]:
        if stage.nombre in EVALUACION:
            status, output = self.command([sys.executable, '-m', 'cc_automation.automatico.evaluacion', '--help'])
            return (status, 'Adaptador de evaluación disponible; no se ha ejecutado.' if status == 'PASS' else output)
        if stage.nombre in ('Adhesión', 'Gestión Documental', 'UIPPE: expedientes'):
            status, output = self.command([sys.executable, '-m', 'cc_automation.automatico.reanudar', '--help'])
            return status, 'Adaptador disponible; no acredita ejecución.' if status == 'PASS' else output
        if stage.nombre == 'UIPPE: indicadores':
            status, output = self.command([sys.executable, '-m', 'cc_automation.automatico.indicadores', '--help'])
            return (status, 'Adaptador de indicadores disponible; no se ha ejecutado.' if status == 'PASS' else output)
        if stage.modulo is None:
            return 'NOT_TESTED', 'No existe un módulo independiente para esta etapa.'
        status, output = self.command([sys.executable, '-m', stage.modulo, '--help'])
        if status != 'PASS':
            return status, output
        if '--programa' in output:
            match = re.search(r'--programa\s+\{([^}]+)\}', output)
            if match and programa not in match.group(1).split(','):
                return 'BLOCKED', 'El módulo no admite este programa.'
        elif programa != 'CC' and stage.modulo not in ('areas.administracion_usuarios',):
            return 'BLOCKED', 'El módulo no declara soporte explícito para este programa.'
        return 'PASS', 'El módulo responde a --help; la operación funcional no se ha ejecutado.'

    def scenarios(self, programa: str) -> dict | None:
        code = ("import json,sys; from cc_automation.orquestador import FlujoIntegral; "
                "r=FlujoIntegral(); r.programa=sys.argv[1]; fs=r.filas(); "
                "valid=[f for f in fs if r.ficticia(f)]; "
                "print(json.dumps({'count':len(valid),'duplicates':sum(len(r.duplicados(f,fs))>1 for f in valid),"
                "'records':valid}))")
        state, output = self.command([sys.executable, '-c', code, programa])
        if state != 'PASS':
            return None
        try:
            value = json.loads(output)
            return value if isinstance(value, dict) else None
        except ValueError:
            return None

    def required_documents(self, programa: str) -> tuple[bool, str]:
        names = {
            'CC': ('Convocatoria2026.pdf', 'ROCapturandoCarbono2026.pdf'),
            'PSA': ('Convocatoria2026.pdf', 'ROPagoServiciosAmbientales2026.pdf'),
        }
        if programa not in names:
            return False, 'No hay documentos oficiales configurados para este programa.'
        for name in names[programa]:
            try:
                with (self.root / 'documentos' / programa / name).open('rb') as source:
                    if source.read(5) != b'%PDF-':
                        return False, 'Un documento requerido no tiene cabecera PDF válida.'
            except OSError:
                return False, 'Falta un documento oficial requerido.'
        return True, 'Se encontraron los dos PDF configurados; contenido normativo no evaluado.'

    @staticmethod
    def selected_record(programa: str, scenarios: dict | None) -> dict | None:
        """Selecciona TEST-01; no elige otro ID si falta o es ambiguo."""
        if not isinstance(scenarios, dict):
            return None
        records = scenarios.get('records') or []
        expected = f'PREDIO FICTICIO {programa}-TEST-01'
        matches = [f for f in records if f.get('programa') == programa and
                   str(f.get('nombre_predio') or '').strip().upper() == expected]
        if len(matches) != 1:
            return None
        record = matches[0]
        if type(record.get('id')) is not int or record['id'] <= 0 or type(record.get('convocatoria_id')) is not int or record['convocatoria_id'] <= 0:
            return None
        return record

    def precondition(self, stage: Stage, programa: str, scenarios: dict | None) -> tuple[bool, str]:
        # Nunca llama a precondiciones interactivas ni usa input().
        if stage.nombre in ('Usuarios', 'Convocatorias', 'Solicitante', 'UIPPE: indicadores'):
            return True, ''
        record = self.selected_record(programa, scenarios)
        if record is None:
            return False, 'Falta un TEST-01 inequívoco del programa; no se elegirá otro.'
        estado = record.get('estado')
        if stage.nombre == 'Delegación: recepción' and not record.get('folio') and estado != 'enviada':
            return False, 'Recepción requiere solicitud enviada.'
        if stage.nombre == 'Delegación: visita' and not record.get('informe_version') and estado != 'recibida':
            return False, 'Visita requiere solicitud recibida.'
        if stage.nombre == 'Delegación: informe' and not record.get('informe_version'):
            return False, 'No hay informe de visita persistido.'
        if stage.nombre == 'Unidad Jurídica' and not record.get('dictamen_juridico'):
            if estado != 'recibida':
                return False, 'Unidad Jurídica requiere solicitud recibida.'
            if programa != 'MFS' and record.get('informe_estado') != 'finalizado':
                return False, 'Falta finalizar el informe de visita; no se forzará el dictamen.'
        if stage.nombre == 'Área Técnica' and record.get('dictamen_juridico') != 'procedente':
            return False, 'Falta dictamen jurídico procedente.'
        if stage.nombre == 'Comité' and (record.get('dictamen_juridico') != 'procedente' or record.get('dictamen_tecnico') != 'factible'):
            return False, 'Faltan dictámenes favorables para la ruta positiva de prueba.'
        return True, 'Precondiciones de lectura satisfechas; no acredita ejecución funcional.'

    def run_evaluation(self, programa: str, stage: Stage, record: dict) -> Result:
        start = monotonic()
        etapa = EVALUACION[stage.nombre]
        folder = self.folder / programa / etapa
        cmd = [sys.executable, '-m', 'cc_automation.automatico.evaluacion',
               '--programa', programa, '--etapa', etapa, '--id', str(record['id']),
               '--convocatoria-id', str(record['convocatoria_id']), '--evidencia', str(folder), '--autorizado']
        status, output = self.command(cmd)
        if status != 'PASS':
            return Result(programa, stage.nombre, status, output + ' Verificar persistencia antes de repetir.', evidencia=str(folder))
        try:
            data = json.loads(output)
            if data.get('estado') not in ('PASS','REUSED','FAIL','BLOCKED'):
                raise ValueError('Resultado inválido')
            return Result(programa, stage.nombre, data['estado'], str(data.get('detalle') or ''),
                          round(monotonic()-start,3), evidencia=str(data.get('evidencia') or folder),
                          origen='por_diagnosticar' if data['estado']=='FAIL' else 'automatizacion', http=data.get('http'))
        except (ValueError, TypeError, AttributeError):
            return Result(programa, stage.nombre, 'BLOCKED', 'Resultado no verificable; consultar API antes de repetir.', evidencia=str(folder))

    def run_indicator(self, programa: str) -> Result:
        start = monotonic()
        output_path = self.folder / programa / 'uippe'
        status, output = self.command([sys.executable, '-m', 'cc_automation.automatico.indicadores', '--programa', programa, '--evidencia', str(output_path)])
        if status != 'PASS':
            return Result(programa, 'UIPPE: indicadores', status, output, round(monotonic() - start, 3))
        try:
            data = json.loads(output)
            if data.get('estado') not in ('PASS', 'FAIL', 'BLOCKED'):
                raise ValueError('Invalid result')
            return Result(programa, 'UIPPE: indicadores', data['estado'], str(data.get('detalle', '')),
                          round(monotonic() - start, 3), evidencia=str(data.get('evidencia') or ''),
                          origen='sistema' if data['estado'] == 'FAIL' else 'automatizacion', http=data.get('http'))
        except (ValueError, TypeError):
            return Result(programa, 'UIPPE: indicadores', 'BLOCKED', 'Resultado no verificable del adaptador.', round(monotonic() - start, 3))

    def reanudar(self, programa, etapa, record, authorized=False, suffix=''):
        folder = self.folder / programa / (etapa + suffix)
        cmd = [sys.executable, '-m', 'cc_automation.automatico.reanudar', '--programa', programa,
               '--etapa', etapa, '--id', str(record['id']), '--convocatoria-id', str(record['convocatoria_id']), '--evidencia', str(folder)]
        if authorized:
            cmd.append('--autorizado')
        status, output = self.command(cmd)
        if status != 'PASS':
            return {'estado':status, 'detalle':output+' Verificar persistencia antes de repetir.', 'evidencia':str(folder)}
        try:
            data = json.loads(output)
            if data.get('estado') not in ('PASS','REUSED','FAIL','BLOCKED','NOT_TESTED'):
                raise ValueError('Estado inválido')
            return data
        except (ValueError, TypeError, AttributeError):
            return {'estado':'BLOCKED','detalle':'Resultado del adaptador no verificable.', 'evidencia':str(folder)}

    @staticmethod
    def from_adapter(programa, stage, data):
        return Result(programa,stage.nombre,data['estado'],str(data.get('detalle') or ''),
                      evidencia=str(data.get('evidencia') or ''),
                      origen='por_diagnosticar' if data['estado']=='FAIL' else 'automatizacion',http=data.get('http'))

    @staticmethod
    def misma_seleccion(inicial, actual):
        return bool(inicial and actual and (inicial['id'],inicial['convocatoria_id'],inicial['nombre_predio']) == (actual['id'],actual['convocatoria_id'],actual['nombre_predio']))

    def run(self, authorized: bool = False) -> int:
        self.folder.mkdir(parents=True, exist_ok=False)
        dep_ok, dep_detail = self.dependencies()
        service_ok, service_detail = local_service(min(self.timeout, 5))
        accounts = self.account_counts() if service_ok else None
        writes = bool(authorized and not self.validation_only)
        self.authorized = writes
        self.consultas = {}
        for programa in self.programas:
            (self.folder / programa).mkdir()
            scenarios = self.scenarios(programa) if service_ok else None
            self.scenario_checks[programa] = scenarios
            selected = self.selected_record(programa, scenarios)
            consulta = {}
            facts = {}
            refresh_count = 0
            uncertain_write = False
            def refresh():
                nonlocal scenarios, consulta, facts, refresh_count
                scenarios = self.scenarios(programa)
                self.scenario_checks[programa] = scenarios
                actual = self.selected_record(programa, scenarios)
                facts = {}; consulta = {}
                if not self.misma_seleccion(selected, actual):
                    consulta = {'estado':'BLOCKED','detalle':'El escenario original ya no es único o cambió de identidad.'}
                    return False
                refresh_count += 1
                consulta = self.reanudar(programa,'consulta',actual,suffix=f'_{refresh_count:02d}')
                self.consultas.setdefault(programa,[]).append(consulta)
                if consulta.get('estado') == 'PASS':
                    facts = consulta.get('hechos') or {}
                    return bool(facts)
                return False
            if selected and dep_ok and service_ok:
                refresh()
            reuse = {'Solicitante':('solicitante','Solicitud previamente enviada (prefolio y estado verificados).'),
                     'Delegación: recepción':('recepcion','Folio y recepción previamente persistidos.'),
                     'Delegación: visita':('visita','Superficie comprobada, polígono y evidencias persistidos; no se repite visita.'),
                     'Delegación: informe':('informe_visita','Informe existente consultado; no implica finalización.'),
                     'Unidad Jurídica':('juridica','Dictamen favorable, marcas jurídicas y FO-PB-505 existentes verificados.'),
                     'Área Técnica':('tecnica','Dictamen factible, superficie y documento persistidos.'),
                     'Comité':('comite','Resolución aprobada y documento existentes verificados; no acredita publicación colectiva.'),
                     'Contrato':('formalizado','Registro de contrato formalizado y estado verificados.'),
                     'Informe final del beneficiario':('informe_final','Documentos del informe final persistidos; no acredita aprobación.'),
                     'Seguimiento':('seguimiento','Compromisos, documentos de verificación aplicables e informe aprobado persistidos.'),
                     'Cierre':('cierre','Resultado de cierre y tres documentos registrados; descarga se verifica aparte.')}
            for stage in STAGES:
                start = monotonic(); name = stage.nombre
                record = self.selected_record(programa,scenarios)
                def res(estado, detalle, origen='automatizacion', evidencia=''):
                    return Result(programa,name,estado,detalle,evidencia=evidencia,origen=origen)
                def reutilizar():
                    campo, detalle = reuse[name]
                    if not facts.get(campo): return None
                    if name == 'Delegación: informe':
                        detalle += f" Estado: {facts.get('informe_estado')}; versión: {facts.get('informe_version')}."
                    return res('REUSED',detalle,evidencia=str(consulta.get('evidencia') or ''))
                if not dep_ok: item=res('BLOCKED',dep_detail)
                elif not service_ok: item=res('BLOCKED',service_detail)
                elif name=='Usuarios':
                    count=accounts.get(programa) if accounts else None
                    item=res('PASS' if count==5 else 'BLOCKED', f'{count}/5 cuentas base activas verificadas en lectura.' if count is not None else 'No se pudo consultar el catálogo de cuentas.')
                elif name=='UIPPE: indicadores':
                    # This is read-only and does not depend on authorization or an expediente.
                    item=self.run_indicator(programa)
                elif name=='Fiduciaria' and programa!='PSA':
                    item=res('NOT_TESTED','El backend reserva Fiduciaria para PSA; aplicabilidad normativa no comprobada.')
                elif not self.misma_seleccion(selected,record):
                    if name=='Convocatorias':
                        ok,detalle=self.required_documents(programa)
                        item=res('NOT_TESTED' if ok else 'BLOCKED',detalle+' No existe adaptador de creación headless.')
                    else:
                        item=res('BLOCKED','Falta TEST-01 inequívoco. Primero crear/seleccionar convocatoria y solicitud ficticia por el flujo autorizado; no se elegirá otro ID.')
                elif not facts:
                    item=res('BLOCKED','No se pudo verificar identidad, titularidad y persistencia por Coordinación: '+str(consulta.get('detalle') or ''),evidencia=str(consulta.get('evidencia') or ''))
                elif name in reuse and facts.get(reuse[name][0]):
                    item=reutilizar()
                elif name=='Convocatorias':
                    item=self.from_adapter(programa,stage,self.reanudar(programa,'convocatoria',record))
                elif name in EVALUACION:
                    etapa=EVALUACION[name]
                    state=facts.get('estado')
                    # Never try the original role after the expediente has left its visible workflow.
                    existente={'juridica':facts.get('dictamen_juridico'),'tecnica':facts.get('dictamen_tecnico'),'comite':facts.get('resolucion')}[etapa]
                    esperado={'juridica':'recibida','tecnica':'dictaminada_juridico','comite':'dictaminada_tecnico'}[etapa]
                    if existente or state!=esperado:
                        item=res('BLOCKED',f'Etapa previa o no elegible: estado={state}; resultado existente={existente or "—"}. No se pudo acreditar toda su evidencia; no se reabrirá ni sobrescribirá.',evidencia=str(consulta.get('evidencia') or ''))
                    else:
                        pre,detalle=self.precondition(stage,programa,scenarios)
                        if not pre: item=res('BLOCKED',detalle)
                        elif uncertain_write: item=res('BLOCKED','Existe una escritura previa sin confirmación; no se ejecutará otra.')
                        elif not writes: item=res('NOT_TESTED','Operación persistente no autorizada o modo solo validación.')
                        else:
                            item=self.run_evaluation(programa,stage,record)
                            uncertain_write=item.estado not in ('PASS','REUSED')
                            refresh()
                elif name=='Adhesión':
                    if facts.get('resolucion')!='aprobada': item=res('BLOCKED','Requiere resolución aprobada.')
                    elif facts.get('estado') not in ('resuelta','formalizada'):
                        item=res('NOT_TESTED','La adhesión no es editable en el estado actual; no se reabrirá.')
                    else:
                        # On uncertain writes this adapter may only inspect existing data.
                        item=self.from_adapter(programa,stage,self.reanudar(programa,'adhesion',record,writes and not uncertain_write))
                        if item.estado=='PASS': refresh()
                        elif item.estado in ('FAIL','BLOCKED') and writes:
                            uncertain_write=True; refresh()
                elif name=='Contrato':
                    if facts.get('adhesion_ids') and not facts.get('formalizado') and facts.get('estado')=='resuelta':
                        item=res('BLOCKED','Adhesión existente, sin contrato formalizado; patrón BUG-GEN-001. No se forzará la transición.', 'sistema',str(consulta.get('evidencia') or ''))
                    else: item=res('BLOCKED','No se verificó formalización. No existe adaptador autorizado para formalizar por el flujo vigente.')
                elif name in ('Informe final del beneficiario','Seguimiento','Cierre') and not facts.get('formalizado'):
                    item=res('BLOCKED','Requiere contrato formalizado; adhesión por sí sola no habilita esta etapa.','precondicion')
                elif name in ('Gestión Documental','UIPPE: expedientes'):
                    if not facts.get('cierre'): item=res('BLOCKED','No hay cierre completo persistido.','precondicion')
                    else: item=self.from_adapter(programa,stage,self.reanudar(programa,'documental' if name=='Gestión Documental' else 'archivo_uippe',record))
                elif name=='Publicación de listas':
                    item=res('NOT_TESTED','La resolución individual no acredita publicación colectiva; no se publicarán listas ni se afectará presupuesto automáticamente.')
                elif name=='Fiduciaria':
                    item=res('NOT_TESTED','No hay adaptador headless de aviso de entrega validado; no se simulará un pago.')
                else:
                    pre,detalle=self.precondition(stage,programa,scenarios)
                    item=res('NOT_TESTED' if pre else 'BLOCKED','No existe adaptador headless de escritura para esta etapa.' if pre else detalle)
                if not item.duracion_segundos: item.duracion_segundos=round(monotonic()-start,3)
                if selected:
                    item.escenario=str(selected.get('nombre_predio') or ''); item.expediente=str(selected.get('id') or '')
                self.results.append(item)
                print(f'[{item.estado}] {programa} | {item.etapa} | expediente={item.expediente or "—"} | {item.duracion_segundos:.3f}s | {item.detalle} | {item.evidencia or "—"}',flush=True)
        self.write_report(dep_detail,service_detail)
        return 1 if any(item.estado in ('FAIL','BLOCKED','NOT_TESTED') for item in self.results) else 0

    def write_report(self, dep_detail: str, service_detail: str) -> None:
        totals = Counter(item.estado for item in self.results)
        evaluated = sum(totals.values())
        percentage = round(100 * totals.get('PASS', 0) / evaluated, 2) if evaluated else 0.0
        functional = [r for r in self.results if r.etapa != 'Usuarios' and r.estado in ('PASS','FAIL')]
        reused = totals.get('REUSED',0)
        coverage = round(100 * (totals.get('PASS',0)+reused)/evaluated,2) if evaluated else 0.0
        functional_pass = sum(r.estado == 'PASS' for r in functional)
        functional_rate = round(100 * functional_pass / len(functional), 2) if functional else None
        duration = round(monotonic() - self.started, 3)
        matrix = {stage.nombre: {programa: next((r.estado for r in self.results if r.programa == programa and r.etapa == stage.nombre), 'NOT_TESTED') for programa in self.programas} for stage in STAGES}
        report = {'modo': 'validacion' if self.validation_only else 'funcional', 'programas': self.programas,
                  'totales': dict(totals), 'porcentaje_pass_sobre_evaluables': percentage, 'porcentaje_pass_o_reused': coverage, 'duracion_segundos': duration,
                  'escrituras_autorizadas':getattr(self,'authorized',False), 'consultas_persistencia':getattr(self,'consultas',{}), 'reused':reused,
                  'dependencias': dep_detail, 'servicio': service_detail, 'escenarios': self.scenario_checks, 'matriz': matrix,
                  'funcionales_verificadas_o_fallidas': len(functional), 'funcionales_pass': functional_pass, 'funcionales_pass_o_reused': functional_pass, 'tasa_funcional_sobre_ejecutadas': functional_rate,
                  'defectos_productivos': [asdict(item) for item in self.results if item.estado == 'FAIL' and item.origen == 'sistema'],
                  'bloqueos_productivos': [asdict(item) for item in self.results if item.estado == 'BLOCKED' and item.origen == 'sistema'],
                  'fallos_por_diagnosticar': [asdict(item) for item in self.results if item.estado == 'FAIL' and item.origen == 'por_diagnosticar'],
                  'limitaciones_automatizacion': [asdict(item) for item in self.results if item.estado in ('BLOCKED', 'NOT_TESTED') and item.origen == 'automatizacion'],
                  'resultados': [asdict(item) for item in self.results]}
        (self.folder / 'resultado.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
        with (self.folder / 'resultados.csv').open('w', encoding='utf-8', newline='') as output:
            writer = csv.DictWriter(output, fieldnames=list(asdict(Result('', '', '', '')).keys()))
            writer.writeheader()
            for item in self.results:
                row = asdict(item)
                row['http'] = json.dumps(row['http'], ensure_ascii=False) if row['http'] else ''
                writer.writerow(row)
        lines = ['# Automatic test summary', '', f"Mode: {report['modo']}", '', '| Stage | ' + ' | '.join(self.programas) + ' |', '|---|' + '---|' * len(self.programas)]
        for stage, row in matrix.items():
            lines.append('| ' + stage + ' | ' + ' | '.join(row[p] for p in self.programas) + ' |')
        lines += ['', f'Totals: {dict(totals)}', f'PASS sobre matriz completa: {percentage}%', f'PASS o REUSED sobre matriz completa: {coverage}%', f'REUSED: {reused} (persistencia previa, no nuevas ejecuciones)', f'Comprobaciones funcionales ejecutadas (incluye consultas UI, excluye REUSED y cuentas): {len(functional)}; PASS: {functional_pass}; tasa: {functional_rate if functional_rate is not None else "no calculable"}', f'Total time: {duration}s']
        (self.folder / 'resumen.md').write_text('\n'.join(lines) + '\n', encoding='utf-8')
        print('\n' + '\n'.join(lines[3:]), flush=True)
        print(f'Evidencia: {self.folder}', flush=True)
