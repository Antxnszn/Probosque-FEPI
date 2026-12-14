"""Interactive local PROBOSQUE test runner without direct database writes."""
import argparse
import json
import os
import re
import subprocess
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from cc_automation.comun.modelos import ROOT

PROGRAMAS = {'CC': 'Capturando Carbono', 'PSA': 'Pago por Servicios Ambientales',
             'RHF': 'Restauración Hidrológico Forestal', 'PS': 'Programa PS',
             'MFS': 'Manejo Forestal Sustentable'}
TIPOS = ('propietario', 'poseedor', 'otro', 'sociedad', 'nucleo_agrario')


@dataclass(frozen=True)
class Etapa:
    nombre: str
    script: str
    resultado: str
    modo: str = ''


ETAPAS = (
    Etapa('Convocatorias', 'areas.convocatorias', 'CONVOCATORIA'),
    Etapa('Solicitante', 'areas.solicitante', 'SOLICITUD'),
    Etapa('Delegación Regional — recepción', 'areas.delegacion_regional', 'DELEGACION', 'recepcion'),
    Etapa('Delegación Regional — visita', 'areas.delegacion_regional', 'DELEGACION', 'visita'),
    Etapa('Delegación Regional — informe (consulta)', 'areas.delegacion_regional', 'DELEGACION', 'informe'),
    Etapa('Unidad Jurídica — revisión manual', 'areas.unidad_juridica', 'JURIDICA'),
    Etapa('Área Técnica', 'areas.area_tecnica', 'TECNICA'),
    Etapa('Comité — resolución', 'areas.comite', 'COMITE'),
    Etapa('Contrato', 'areas.contrato', 'CONTRATO'),
    Etapa('Seguimiento', 'areas.seguimiento', 'SEGUIMIENTO'),
    Etapa('Gestión Documental', 'areas.gestion_documental', 'DOCUMENTAL'),
    Etapa('UIPPE', 'areas.uippe', 'UIPPE'),
    Etapa('Fiduciaria', 'areas.fiduciaria', 'FIDUCIARIA'),
    Etapa('Órgano de Control', 'areas.organo_control', 'CONTROL'),
)


class FlujoIntegral:
    def __init__(self) -> None:
        self.raiz = Path(ROOT)
        self.carpeta = self.raiz / 'evidencias' / 'flujo_integral' / datetime.now().strftime('%Y%m%d_%H%M%S_%f')
        self.programa = 'CC'
        self.contextos = {p: {} for p in PROGRAMAS}
        self.reporte = {'estado': 'EN_CURSO', 'etapas': []}
        self.etapas = ETAPAS
        self.ultimo = None
        self.siguiente = 1
        self.cola = []

    @property
    def contexto(self) -> dict:
        return self.contextos[self.programa]

    def guardar(self) -> None:
        self.reporte.update({'programa_activo': self.programa, 'contextos': self.contextos})
        self.carpeta.mkdir(parents=True, exist_ok=True)
        destino = self.carpeta / 'resultado.json'
        temporal = destino.with_suffix('.tmp')
        temporal.write_text(json.dumps(self.reporte, ensure_ascii=False, indent=2), encoding='utf-8')
        temporal.replace(destino)

    def registrar(self, numero: int, estado: str, detalle: str, **extra) -> str:
        self.reporte['etapas'].append({'intento': len(self.reporte['etapas']) + 1,
            'fecha': datetime.now().isoformat(), 'programa': self.programa,
            'numero': numero, 'nombre': self.etapas[numero - 1].nombre,
            'estado': estado, 'detalle': detalle, 'contexto': dict(self.contexto), **extra})
        print(f'[{estado}] {detalle}', flush=True)
        self.guardar()
        return estado

    def filas(self) -> list[dict]:
        """Read only the local database. Do not authorize the stage if verification fails."""
        if self.programa not in PROGRAMAS:
            raise ValueError('Programa desconocido.')
        compose = self.raiz.parent / 'infra' / 'docker-compose.yml'
        if not compose.is_file():
            raise RuntimeError(f'No existe {compose}. Verifica ROOT en comun/modelos.py.')
        sql = f"""SELECT COALESCE(json_agg(row_to_json(t) ORDER BY t.id), '[]'::json)
            FROM (SELECT id, programa, convocatoria_id, nombre_predio, delegacion,
            estado, prefolio, folio, dictamen_juridico, dictamen_tecnico,
            validacion_superficie->>'comprobada' AS comprobada,
            informe_visita->>'estado' AS informe_estado,
            informe_visita->>'version' AS informe_version
            FROM solicitud WHERE programa = '{self.programa}') t;"""
        cmd = ['docker', 'compose', '-f', str(compose), 'exec', '-T', 'db',
               'psql', '-X', '-v', 'ON_ERROR_STOP=1', '-U', 'probosque',
               '-d', 'fepi_expediente_digital', '-At', '-c', sql]
        r = subprocess.run(cmd, cwd=self.raiz.parent, capture_output=True, text=True, timeout=25)
        if r.returncode:
            raise RuntimeError('No se pudo verificar BD local: ' + r.stderr.strip()[-500:])
        datos = json.loads(r.stdout)
        if not isinstance(datos, list):
            raise RuntimeError('Resultado de BD inválido.')
        return datos

    def ficticia(self, fila: dict) -> bool:
        return bool(re.fullmatch(rf'PREDIO FICTICIO {self.programa}-TEST-\d{{2}}',
                                 str(fila.get('nombre_predio') or '').strip(), re.I))

    def duplicados(self, fila: dict, filas: list[dict]) -> list[dict]:
        return [f for f in filas if f.get('convocatoria_id') == fila.get('convocatoria_id')
                and str(f.get('nombre_predio') or '').strip().casefold() == str(fila.get('nombre_predio') or '').strip().casefold()]

    def seleccionar_fila(self, fila: dict, filas: list[dict]) -> None:
        if not self.ficticia(fila) or fila.get('programa') != self.programa:
            raise RuntimeError('Solo se permiten expedientes ficticios del programa activo.')
        if len(self.duplicados(fila, filas)) != 1:
            raise RuntimeError('Hay expedientes duplicados para el mismo escenario y convocatoria. No se modificará ninguno.')
        self.contexto.update({'solicitud_id': fila['id'], 'convocatoria_id': fila['convocatoria_id'],
                              'prefolio': fila.get('prefolio'), 'folio': fila.get('folio')})

    def expediente(self) -> dict:
        ident = self.contexto.get('solicitud_id')
        if not ident:
            raise RuntimeError('Selecciona un expediente con e o completa Solicitante. No se elegirá otro automáticamente.')
        filas = self.filas()
        fila = next((f for f in filas if f['id'] == ident), None)
        if not fila or fila.get('convocatoria_id') != self.contexto.get('convocatoria_id'):
            raise RuntimeError('El expediente no pertenece al contexto activo.')
        self.seleccionar_fila(fila, filas)
        return fila

    def elegir_expediente(self, identificador=None) -> None:
        filas = self.filas()
        propias = [f for f in filas if self.ficticia(f)]
        for f in propias:
            marca = ' [DUPLICADO]' if len(self.duplicados(f, filas)) > 1 else ''
            print(f"ID {f['id']} | convocatoria {f['convocatoria_id']} | {f['nombre_predio']} | {f['estado']} | {f.get('folio') or f.get('prefolio') or '-'}{marca}")
        if not propias:
            raise RuntimeError('No hay expedientes ficticios de este programa. Usa Convocatorias y Solicitante.')
        valor = str(identificador) if identificador is not None else input('ID de expediente (Enter cancela): ').strip()
        if not valor:
            return
        if not valor.isdigit() or int(valor) <= 0:
            raise ValueError('ID inválido.')
        fila = next((f for f in propias if f['id'] == int(valor)), None)
        if not fila:
            raise RuntimeError('ID no elegible para el programa activo.')
        self.seleccionar_fila(fila, filas)
        self.siguiente = 3
        self.cola.clear()
        self.guardar()
        print(f"[CONTEXTO] Expediente {fila['id']} seleccionado; estado real: {fila['estado']}.")

    def ayuda(self, etapa: Etapa) -> str:
        p = subprocess.run(['uv', 'run', '--directory', str(self.raiz), '-m', etapa.script, '--help'],
                           cwd=self.raiz, capture_output=True, text=True, timeout=60)
        if p.returncode:
            raise RuntimeError(f'Módulo no disponible: {etapa.script}. ' + (p.stderr or p.stdout).strip()[-500:])
        return p.stdout

    @staticmethod
    def opcion(ayuda: str, nombre: str) -> bool:
        return bool(re.search(r'(?<![\w-])' + re.escape(nombre) + r'(?![\w-])', ayuda))

    def args_programa(self, etapa: Etapa, ayuda: str) -> list[str]:
        # Do not assume program compatibility merely because a menu or module exists.
        if self.opcion(ayuda, '--programa'):
            opciones = re.search(r'--programa\s+\{([^}]+)\}', ayuda)
            if opciones and self.programa not in [v.strip() for v in opciones.group(1).split(',')]:
                raise RuntimeError(f'{etapa.script} todavía no admite {self.programa}.')
            if not opciones and self.programa not in ('CC', 'PSA'):
                raise RuntimeError('No se pudo verificar que el CLI acepte este programa.')
            return ['--programa', self.programa]
        if self.programa != 'CC':
            raise RuntimeError(f'{etapa.script} no declara --programa; no se ejecutará para {self.programa}.')
        return []

    def preparar_solicitud(self, ayuda: str) -> tuple[list[str], dict | None]:
        conv = self.contexto.get('convocatoria_id')
        if not conv:
            raise RuntimeError('Ejecuta Convocatorias o selecciona una convocatoria con c.')
        if self.contexto.get('solicitud_id'):
            return [], self.expediente()
        if not all(self.opcion(ayuda, x) for x in ('--convocatoria-id', '--escenario', '--accion')):
            raise RuntimeError('Solicitante necesita selección explícita de convocatoria, escenario y acción.')
        if self.programa not in ('CC', 'PSA'):
            raise RuntimeError('No se han verificado los escenarios ficticios de este programa; adapta Solicitante antes de crear solicitudes.')
        print('\nEscenario de prueba:')
        for i, t in enumerate(TIPOS, 1):
            print(f'{i}. {t}')
        v = input('Caso (Enter cancela): ').strip()
        if not v:
            raise InterruptedError('Selección cancelada.')
        if not v.isdigit() or not 1 <= int(v) <= len(TIPOS):
            raise ValueError('Caso inválido.')
        n = int(v)
        codigo = f'{self.programa}-TEST-{n:02d}'
        esperado = {'convocatoria_id': conv, 'nombre_predio': f'PREDIO FICTICIO {codigo}'}
        filas = self.filas()
        coincidencias = self.duplicados(esperado, filas)
        if len(coincidencias) > 1:
            raise RuntimeError(f'Duplicados detectados: {[f["id"] for f in coincidencias]}. No se creará otro.')
        if coincidencias:
            self.seleccionar_fila(coincidencias[0], filas)
            return [], coincidencias[0]
        if input(f'Crear solicitud ficticia {codigo} en convocatoria {conv}? [s/N]: ').strip().lower() != 's':
            raise InterruptedError('Creación cancelada.')
        return ['--convocatoria-id', str(conv), '--escenario', codigo, '--accion', 'enviar'], None

    def precondicion(self, etapa: Etapa, fila: dict) -> str | None:
        estado = fila.get('estado')
        if etapa.modo == 'recepcion':
            if fila.get('folio') and estado != 'enviada':
                return 'Recepción ya registrada; no se repetirá.'
            if estado != 'enviada':
                raise RuntimeError('La recepción requiere estado enviada.')
        if etapa.modo in ('visita', 'informe') and estado != 'recibida':
            raise RuntimeError('Esta etapa requiere expediente recibido. No se reabrirá un expediente dictaminado.')
        if etapa.modo == 'visita' and (fila.get('comprobada') is not None or fila.get('informe_version')):
            raise RuntimeError('Existen datos de visita; usa etapa 5 para consulta. No se sobrescribirá la visita.')
        if etapa.modo == 'informe' and not fila.get('informe_version'):
            raise RuntimeError('No existe informe persistido para consultar.')
        if etapa.resultado == 'JURIDICA':
            if not fila.get('folio'):
                raise RuntimeError('Unidad Jurídica requiere un expediente con folio de recepción.')
        if etapa.resultado == 'TECNICA':
            if fila.get('dictamen_tecnico'):
                return f"Dictamen técnico existente: {fila['dictamen_tecnico']}. No se repetirá."
            if estado != 'dictaminada_juridico' or fila.get('dictamen_juridico') != 'procedente':
                raise RuntimeError('Área Técnica requiere dictamen jurídico procedente.')
        if etapa.resultado == 'COMITE' and estado != 'dictaminada_tecnico':
            raise RuntimeError('Comité requiere un expediente dictaminado técnicamente; no se repetirá una resolución existente.')
        if etapa.resultado == 'FIDUCIARIA' and self.programa != 'PSA':
            raise RuntimeError('Fiduciaria solo está confirmada para PSA en los módulos compartidos.')
        return None

    def validar(self, etapa: Etapa, r: dict, codigo: int) -> tuple[bool, str]:
        if codigo != 0:
            return False, f'Proceso terminó con código {codigo}; revisar evidencia.'
        if r.get('programa') not in (None, self.programa):
            return False, 'El resultado corresponde a otro programa.'
        bloqueos = [str(x.get('detalle') or x.get('etapa') or 'Fallo') for x in r.get('resultados', []) if x.get('estado') in ('FAIL', 'BLOCKED')]
        if bloqueos:
            return False, '; '.join(bloqueos)
        k = etapa.resultado
        if k == 'CONVOCATORIA':
            fila = r.get('convocatoria') or {}
            ident = fila.get('id')
            claves = [p.get('clave') if isinstance(p, dict) else p for p in fila.get('programas', [])]
            if r.get('estado') != 'LISTA' or not ident or claves != [self.programa]:
                return False, r.get('detalle') or 'Convocatoria no confirmada como exclusiva del programa.'
            if self.contexto.get('convocatoria_id') not in (None, ident):
                return False, 'La convocatoria devuelta no coincide con la seleccionada.'
            self.contexto['convocatoria_id'] = ident
            return True, f'Convocatoria {ident} abierta.'
        ident = r.get('solicitud_id')
        if not ident or (self.contexto.get('solicitud_id') not in (None, ident)):
            return False, 'Resultado sin el expediente explícitamente seleccionado.'
        filas = self.filas()
        fila = next((f for f in filas if f['id'] == ident), None)
        if not fila or not self.ficticia(fila) or fila['convocatoria_id'] != self.contexto.get('convocatoria_id') or len(self.duplicados(fila, filas)) != 1:
            return False, 'No coincide programa/convocatoria/escenario único en BD.'
        if k == 'SOLICITUD':
            ok = r.get('estado_final') == 'enviada' and fila['estado'] == 'enviada' and bool(r.get('prefolio')) and r.get('prefolio') == fila.get('prefolio')
            # Keep the ID even for a draft to avoid creating another application on retry.
            self.seleccionar_fila(fila, filas)
            return ok, 'Solicitud enviada y verificada.' if ok else 'Solicitud encontrada, pero envío no confirmado.'
        self.seleccionar_fila(fila, filas)
        persistio = r.get('persistencia_verificada') is True
        if k == 'DELEGACION':
            if etapa.modo == 'recepcion':
                ok = persistio and fila['estado'] == 'recibida' and bool(fila.get('folio'))
            else:
                ok = persistio and fila.get('comprobada') is not None and bool(fila.get('informe_version'))
        elif k == 'JURIDICA':
            ok = (r.get('modo') == 'manual' and r.get('consulta_verificada') is True
                  and persistio and len(r.get('fo_pb_505') or []) == 1
                  and r.get('estado_final') == fila.get('estado')
                  and r.get('dictamen_juridico') == fila.get('dictamen_juridico')
                  and fila.get('dictamen_juridico') in ('procedente', 'no_procedente'))
            if not ok:
                return False, 'Dictamen jurídico no verificado; revisar evidencia.'
            if fila.get('dictamen_juridico') == 'no_procedente':
                return True, 'Dictamen no procedente y FO-PB-505 verificados; Área Técnica no aplica.'
            return True, 'Dictamen jurídico procedente y FO-PB-505 verificados.'
        elif k == 'TECNICA':
            ok = persistio and fila.get('dictamen_tecnico') in ('factible', 'no_factible')
        elif k == 'COMITE':
            ok = persistio and (r.get('resolucion') or {}).get('resultado') == 'aprobada'
        elif k == 'CONTRATO':
            ok = persistio and r.get('formalizado') is True
        elif k == 'SEGUIMIENTO':
            ok = persistio and bool((r.get('cierre_final') or {}).get('tipo'))
        elif k in ('DOCUMENTAL', 'UIPPE'):
            ok = {a.get('clave') for a in r.get('archivos', [])} == {'pagos', 'predio', 'administrativo'}
            if k == 'UIPPE':
                ok = ok and any(x.get('etapa') == f'Indicadores {self.programa}' and x.get('estado') == 'PASS' for x in r.get('resultados', []))
        else:
            ok = persistio
        return bool(ok), f'{etapa.nombre}: resultado confirmado en expediente {ident}.' if ok else f'{etapa.nombre}: operación no confirmada; revisar resultado del módulo.'

    def ejecutar(self, numero: int) -> str:
        etapa = self.etapas[numero - 1]
        self.ultimo = numero
        print(f'\n=== {self.programa} | {numero}. {etapa.nombre} ===', flush=True)
        archivo = self.carpeta / self.programa / f'{len(self.reporte["etapas"]) + 1:03d}_{numero:02d}_{etapa.resultado.lower()}.json'
        try:
            if etapa.resultado == 'FIDUCIARIA' and self.programa == 'CC':
                return self.registrar(numero, 'NO_APLICA', 'Fiduciaria está implementada para PSA, no para el flujo CC compartido.')
            ayuda = self.ayuda(etapa)
            args = self.args_programa(etapa, ayuda)
            if numero == 1:
                conv = self.contexto.get('convocatoria_id')
                if conv:
                    if not self.opcion(ayuda, '--convocatoria-id'):
                        raise RuntimeError('El módulo no permite reutilización explícita de convocatoria.')
                    args += ['--convocatoria-id', str(conv)]
            elif numero == 2:
                extra, existente = self.preparar_solicitud(ayuda)
                if existente:
                    self.guardar()
                    if not existente.get('prefolio') or existente.get('estado') == 'borrador':
                        return self.registrar(numero, 'BLOCKED', f"Borrador existente ID {existente['id']}. Recuperarlo desde la interfaz; no se creará otro.")
                    return self.registrar(numero, 'REUSED', f"Solicitud existente ID {existente['id']}, estado {existente['estado']}; sin crear duplicados.")
                args += extra
            else:
                fila = self.expediente()
                previa = self.precondicion(etapa, fila)
                if previa:
                    return self.registrar(numero, 'REUSED', previa)
                if etapa.resultado in ('COMITE', 'CONTRATO', 'SEGUIMIENTO', 'FIDUCIARIA', 'CONTROL') and any(
                    e['numero'] == numero and e['programa'] == self.programa and e['estado'] == 'PASS'
                    and e['contexto'].get('solicitud_id') == fila['id']
                    and e['contexto'].get('convocatoria_id') == fila['convocatoria_id']
                    for e in self.reporte['etapas']
                ):
                    return self.registrar(numero, 'REUSED', 'Esta operación ya fue confirmada en esta sesión; no se repetirá una escritura.')
                if not self.opcion(ayuda, '--id'):
                    raise RuntimeError('El módulo no admite selección explícita --id.')
                args += ['--id', str(fila['id'])]
                if self.opcion(ayuda, '--convocatoria-id'):
                    args += ['--convocatoria-id', str(fila['convocatoria_id'])]
                if etapa.modo:
                    if not self.opcion(ayuda, '--etapa'):
                        raise RuntimeError('Actualiza Delegación a la versión con recepción, visita e informe separados.')
                    args += ['--etapa', etapa.modo]
                    correo = {'toluca': 'delegacion01@example.test', 'naucalpan': 'delegacion02@example.test'}.get(str(fila.get('delegacion') or '').casefold())
                    if not correo:
                        correo = input(f"Cuenta ficticia de Delegación {fila.get('delegacion')}: ").strip()
                    if not correo.lower().endswith('@example.test'):
                        raise RuntimeError('Se requiere una cuenta ficticia de Delegación.')
                    args += ['--correo', correo]
            archivo.parent.mkdir(parents=True, exist_ok=True)
            entorno = os.environ.copy()
            entorno[f'{self.programa}_FLUJO_{etapa.resultado}_RESULTADO'] = str(archivo)
            # Compatibility with older modules: unique output path for this attempt.
            entorno[f'CC_FLUJO_{etapa.resultado}_RESULTADO'] = str(archivo)
            proceso = subprocess.run(['uv', 'run', '--directory', str(self.raiz), '-m', etapa.script, *args],
                                     cwd=self.raiz, env=entorno, check=False)
            if not archivo.is_file():
                return self.registrar(numero, 'BLOCKED', f'Sin evidencia verificable (código {proceso.returncode}).', codigo=proceso.returncode)
            resultado = json.loads(archivo.read_text(encoding='utf-8'))
            if not isinstance(resultado, dict):
                raise ValueError('El resultado del módulo no es un objeto JSON.')
            ok, detalle = self.validar(etapa, resultado, proceso.returncode)
            fallos = [x for x in resultado.get('resultados', []) if x.get('estado') == 'FAIL']
            estado = 'PASS' if ok else 'FAIL' if fallos else 'BLOCKED'
            if fallos:
                detalle = '; '.join(str(x.get('detalle') or x.get('etapa') or 'Fallo') for x in fallos)
            return self.registrar(numero, estado, detalle, codigo=proceso.returncode, resultado=str(archivo))
        except (KeyboardInterrupt, InterruptedError, EOFError):
            return self.registrar(numero, 'CANCELADO', 'Etapa interrumpida. Puede haber datos parciales; se verificará BD antes de repetir.')
        except Exception as exc:
            return self.registrar(numero, 'BLOCKED', str(exc) or type(exc).__name__, resultado=str(archivo) if archivo.is_file() else None)

    def elegir_programa(self) -> None:
        print('\nProgramas del sistema:')
        for i, (clave, nombre) in enumerate(PROGRAMAS.items(), 1):
            print(f'{i}. {clave} — {nombre}')
        v = input('Programa (número o clave; Enter cancela): ').strip().upper()
        if not v:
            return
        if v.isdigit() and 1 <= int(v) <= len(PROGRAMAS):
            v = list(PROGRAMAS)[int(v) - 1]
        if v not in PROGRAMAS:
            raise ValueError('Programa inválido.')
        self.programa = v
        self.siguiente = 1
        self.ultimo = None
        self.cola.clear()
        self.guardar()
        print(f'[CONTEXTO] {v}. Cada programa conserva su propia convocatoria y expediente.')
        if v not in ('CC', 'PSA'):
            print('[AVISO] Compatibilidad pendiente de verificar; los módulos no compatibles se bloquearán.')

    def menu(self) -> None:
        print(f'\n=== {self.programa} | Convocatoria: {self.contexto.get("convocatoria_id", "-")} | Solicitud: {self.contexto.get("solicitud_id", "-")} ===')
        for i, etapa in enumerate(self.etapas, 1):
            print(f'{i:2}. {etapa.nombre}')
        print('Enter: siguiente | r: repetir | p: programa | e: expediente existente')
        print('c: elegir convocatoria | n: otro escenario | m: menú | 0: terminar')
        if self.siguiente is not None:
            print(f'Siguiente propuesta: {self.siguiente}. {self.etapas[self.siguiente - 1].nombre}')

    def numeros(self, valor: str) -> list[int]:
        try:
            nums = sorted(set(int(p.strip()) for p in valor.split(',')))
        except ValueError:
            raise ValueError('Introduce números separados por comas o una opción del menú.') from None
        if not nums or any(not 1 <= n <= len(self.etapas) for n in nums):
            raise ValueError('Número de etapa fuera de rango.')
        return nums

    def run(self) -> None:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument('--programa', type=str.upper, choices=PROGRAMAS)
        parser.add_argument('--etapas', help='Cola inicial, números separados por comas; se revisa cada etapa.')
        parser.add_argument('--solicitud-id', type=int)
        parser.add_argument('--convocatoria-id', type=int)
        parser.add_argument('--automatico', action='store_true', help='Ejecutar la comprobación multiprograma sin menú interactivo.')
        parser.add_argument('--excluir', nargs='+', type=str.upper, choices=PROGRAMAS, default=[], help='Programas excluidos del modo automático.')
        parser.add_argument('--solo-validacion', action='store_true', help='Realizar solo comprobaciones sin escrituras.')
        parser.add_argument('--timeout', type=float, default=30, help='Tiempo máximo por proceso, en segundos.')
        args = parser.parse_args()
        if not args.automatico and (args.excluir or args.solo_validacion or args.timeout != 30):
            parser.error('--excluir, --solo-validacion y --timeout requieren --automatico.')
        if args.automatico:
            if args.etapas or args.solicitud_id is not None or args.convocatoria_id is not None:
                parser.error('El modo automático aún no admite seleccionar etapas ni expedientes desde el CLI.')
            from cc_automation.automatico.ejecutor import AutomaticRunner, select_programs
            try:
                programas = select_programs(args.programa, args.excluir)
                runner = AutomaticRunner(programas, args.solo_validacion, args.timeout)
            except ValueError as exc:
                parser.error(str(exc))
            autorizado = False
            if not args.solo_validacion:
                print('Programas: ' + ', '.join(programas))
                print('Solo se ejecutarán adaptadores automáticos verificados. Los demás quedarán sin probar.')
                try:
                    autorizado = input('¿Autorizas operaciones de prueba persistentes en expedientes ficticios locales? [s/N]: ').strip().lower() == 's'
                except (EOFError, KeyboardInterrupt):
                    print('\nAutorización no concedida.')
            raise SystemExit(runner.run(authorized=autorizado))
        self.programa = args.programa or 'CC'
        self.guardar()
        try:
            if args.convocatoria_id:
                if args.convocatoria_id <= 0:
                    print('[BLOCKED] ID de convocatoria inválido.')
                else:
                    self.contexto['convocatoria_id'] = args.convocatoria_id
            if args.solicitud_id is not None:
                try:
                    self.elegir_expediente(args.solicitud_id)
                except Exception as exc:
                    print(f'[BLOCKED] {exc}')
            if args.etapas:
                try:
                    self.cola = self.numeros(args.etapas)
                    self.siguiente = self.cola[0]
                except ValueError as exc:
                    print(f'[BLOCKED] {exc}')
            while True:
                self.menu()
                try:
                    v = input('Opción: ').strip().lower()
                    if v == '0':
                        if input('¿Terminar sesión y guardar resumen? [s/N]: ').strip().lower() == 's':
                            break
                        continue
                    if v == 'p':
                        self.elegir_programa(); continue
                    if v == 'e':
                        self.elegir_expediente(); continue
                    if v == 'c':
                        valor = input('ID de convocatoria existente (Enter cancela): ').strip()
                        if valor:
                            if not valor.isdigit() or int(valor) <= 0:
                                raise ValueError('ID inválido.')
                            self.contexto.clear()
                            self.contexto['convocatoria_id'] = int(valor)
                            self.siguiente = 1
                            self.cola.clear()
                            self.guardar()
                        continue
                    if v == 'n':
                        if input('¿Seleccionar otro escenario sin borrar el expediente actual? [s/N]: ').strip().lower() == 's':
                            conv = self.contexto.get('convocatoria_id')
                            self.contexto.clear()
                            if conv:
                                self.contexto['convocatoria_id'] = conv
                            self.siguiente = 2
                            self.cola.clear()
                            self.guardar()
                        continue
                    if v == 'm':
                        self.cola.clear(); continue
                    if v == 'r':
                        if self.ultimo is None:
                            raise ValueError('Todavía no hay etapa para repetir.')
                        numero = self.ultimo
                    elif not v:
                        if self.siguiente is None:
                            print('No hay más etapas propuestas. Elige otra opción o 0.'); continue
                        numero = self.siguiente
                    else:
                        self.cola = self.numeros(v)
                        numero = self.cola[0]
                    estado = self.ejecutar(numero)
                    if estado in ('PASS', 'REUSED', 'NO_APLICA'):
                        if numero in self.cola:
                            self.cola.remove(numero)
                        self.siguiente = self.cola[0] if self.cola else (numero + 1 if numero < len(self.etapas) else None)
                    else:
                        self.siguiente = numero
                        print('No se avanzará automáticamente. Repite, cambia de etapa o programa.')
                except KeyboardInterrupt:
                    print('\n[PAUSA] La sesión sigue activa. Usa 0 para terminar.')
                except EOFError:
                    print('\nEntrada cerrada. Guardando sesión.')
                    break
                except Exception as exc:
                    print(f'[BLOCKED] {exc}. El menú sigue activo.')
        finally:
            ultimos = {}
            for e in self.reporte['etapas']:
                c = e['contexto']
                ultimos[(e['programa'], c.get('convocatoria_id'), c.get('solicitud_id'), e['numero'])] = e['estado']
            self.reporte['estado'] = ('NOT_VERIFIED' if not ultimos else
                                      'BLOCKED' if any(s not in ('PASS', 'REUSED', 'NO_APLICA') for s in ultimos.values()) else 'EJECUTADO')
            self.guardar()
            print(f'\nSesión terminada. Resultado: {self.reporte["estado"]}. No implica flujo E2E completo.')
            for estado in ('PASS', 'FAIL', 'BLOCKED', 'NOT_TESTED', 'REUSED', 'CANCELADO', 'NO_APLICA'):
                print(f'{estado}: {sum(e["estado"] == estado for e in self.reporte["etapas"])}')
            print(f'Evidencia: {self.carpeta / "resultado.json"}')
