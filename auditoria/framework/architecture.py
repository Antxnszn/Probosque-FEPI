"""Inventario estático conservador: no importa ni ejecuta el código auditado."""
import ast
import csv
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SERVICES = ('orquestador', 'convocatorias', 'expediente-digital', 'dictaminacion', 'formalizacion-seguimiento', 'metricas-cierre')
FIELDS = ['ID', 'programa', 'actor', 'componente frontend', 'método HTTP', 'endpoint', 'servicio', 'función backend', 'persistencia', 'dependencias', 'estado', 'observaciones']


def parse(path):
    return ast.parse(path.read_text(encoding='utf-8'), filename=str(path))


def rel(path, line):
    return f'{path.relative_to(ROOT)}:{line}'


def normalized(path):
    path = re.sub(r'\$\{[^}]+\}', '{param}', path).split('?')[0]
    return re.sub(r'\{[^}]+\}', '{param}', path).rstrip('/') or '/'


def mounted_modules(service):
    tree = parse(ROOT / 'services' / service / 'app' / 'main.py')
    imports = {}
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and n.module and n.module.startswith('app.'):
            for alias in n.names:
                if alias.name == 'router':
                    imports[alias.asname or alias.name] = n.module.split('.')[-1]
    mounts = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute) and n.func.attr == 'include_router' and n.args and isinstance(n.args[0], ast.Name):
            if n.args[0].id in imports:
                mounts.add(imports[n.args[0].id])
    return mounts


def models(service):
    raices = [ROOT / 'services' / service / 'app']
    result = {}
    for raiz in raices:
        candidatos = [raiz / 'infraestructura' / 'modelos.py', raiz / 'modelos.py']
        path = next((c for c in candidatos if c.exists()), None)
        if path is None:
            continue
        for n in parse(path).body:
            if isinstance(n, ast.ClassDef):
                for x in n.body:
                    if isinstance(x, ast.Assign) and any(isinstance(t, ast.Name) and t.id == '__tablename__' for t in x.targets) and isinstance(x.value, ast.Constant):
                        result[n.name] = x.value.value
    return result


def backend_routes():
    result = []
    for service in SERVICES:
        app = ROOT / 'services' / service / 'app'
        mounted = mounted_modules(service)
        tables = models(service)
        for path in sorted(r for r in app.rglob('*.py') if '__pycache__' not in r.parts):
            tree = parse(path)
            prefixes = {}
            for node in tree.body:
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call) and isinstance(node.value.func, ast.Name) and node.value.func.id == 'APIRouter':
                    prefix = next((k.value.value for k in node.value.keywords if k.arg == 'prefix' and isinstance(k.value, ast.Constant)), '')
                    for target in node.targets:
                        if isinstance(target, ast.Name): prefixes[target.id] = prefix
            for fn in tree.body:
                if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
                names = {n.id for n in ast.walk(fn) if isinstance(n, ast.Name)}
                direct_tables = sorted(tables[n] for n in names if n in tables)
                for d in fn.decorator_list:
                    if not (isinstance(d, ast.Call) and isinstance(d.func, ast.Attribute) and isinstance(d.func.value, ast.Name) and d.args and isinstance(d.args[0], ast.Constant) and isinstance(d.args[0].value, str)): continue
                    owner, method = d.func.value.id, d.func.attr
                    if method not in ('get', 'post', 'put', 'patch', 'delete', 'api_route'): continue
                    if owner != 'app' and owner not in prefixes: continue
                    methods = [method.upper()]
                    if method == 'api_route':
                        methods = next(([e.value for e in k.value.elts if isinstance(e, ast.Constant)] for k in d.keywords if k.arg == 'methods' and isinstance(k.value, (ast.List, ast.Tuple))), ['?'])
                    for verb in methods:
                        url = prefixes.get(owner, '') + d.args[0].value
                        result.append(dict(service=service, path=path, line=d.lineno, function=fn.name, method=verb, url=url, active=owner == 'app' or path.stem in mounted, tables=direct_tables, source=ast.get_source_segment(path.read_text(encoding='utf-8'), fn) or ''))
    return result


def frontend_calls():
    result = []
    pattern = re.compile(r'\b(apiTramite|abrirDocumento|abrirArchivo|descargarArchivo)\s*(?:<[^;\n]*?>)?\s*\(\s*([\x27"`])([^\x27"`\n]+)\2', re.M)
    for path in sorted((ROOT / 'frontend/src/features/tramite').glob('*.tsx')):
        text = path.read_text(encoding='utf-8')
        for m in pattern.finditer(text):
            helper, url = m.group(1), m.group(3)
            if not url.startswith('/'): continue
            tail = text[m.end():m.end()+180]
            verbmatch = re.match(r'\s*,\s*\{\s*method\s*:\s*[\x27"](GET|POST|PUT|PATCH|DELETE)', tail)
            verb = verbmatch.group(1) if verbmatch else ('POST' if helper == 'abrirDocumento' else 'GET')
            if helper in ('abrirArchivo', 'descargarArchivo') and url.startswith('/api/tramite/v1'): url = url.removeprefix('/api/tramite/v1')
            result.append(dict(path=path, line=text.count('\n', 0, m.start())+1, url='/api/tramite/v1'+url, method=verb, helper=helper))
    return result


def inventory():
    routes, calls = backend_routes(), frontend_calls()
    public = [r for r in routes if r['service'] == 'orquestador' and r['active'] and '{resto:path}' not in r['url']]
    rows = []
    def add(**kwargs):
        rows.append({k: kwargs.get(k, '') for k in FIELDS})
    for r in routes:
        if r['url'] in ('/health', '/interno/v1/bus/eco') or r['url'].endswith('/pendiente') or '{resto:path}' in r['url']: continue
        match = [c for c in calls if c['method'] == r['method'] and normalized(c['url']) == normalized(r['url'])] if r['service'] == 'orquestador' else []
        source = r['source']
        dependencies = []
        roles = sorted(set(re.findall(r'"(solicitante|delegacion|area_tecnica|unidad_juridica|comite|administracion_finanzas|seguimiento|gestion_documental|uippe|fiduciaria|super_admin)"', source)))
        internal = [x for x in routes if x['active'] and x['service'] in ('convocatorias', 'expediente-digital') and x['method'] == r['method'] and normalized(x['url'].removeprefix('/interno/v1')) == normalized(r['url'].removeprefix('/api/tramite/v1'))] if r['service'] == 'orquestador' else []
        if internal:
            dependencies.append('posible ruta interna homóloga: ' + '; '.join(x['service'] + ':' + rel(x['path'], x['line']) + ' ' + x['function'] for x in internal))
        for name in ('convocatorias', 'expediente_digital', 'dictaminacion', 'formalizacion_seguimiento', 'metricas_cierre'):
            if name + '_url' in source: dependencies.append(name.replace('_', '-'))
        if r['path'].name == 'solicitudes_proxy.py': dependencies.append('expediente-digital: reenvío por helper; verificar ruta y método')
        if r['path'].name == 'convocatorias_proxy.py': dependencies.append('convocatorias: reenvío por helper; verificar ruta y método')
        state = 'declarado_no_montado' if not r['active'] else ('coincidencia_estatica_frontend' if match else ('sin_llamada_literal_detectada' if r['service'] == 'orquestador' else 'ruta_interna_montada'))
        add(programa='CC/PSA/RHF compartido o condicional; revisar regla', actor=', '.join(roles) or 'no inferido; revisar autorización', **{'componente frontend': '; '.join(rel(c['path'], c['line']) for c in match), 'método HTTP': r['method'], 'endpoint': r['url'], 'servicio': r['service'], 'función backend': f"{rel(r['path'], r['line'])} {r['function']}", 'persistencia': ('modelos directos: '+', '.join(r['tables']) if r['tables'] else 'no determinada por referencias directas'), 'dependencias': '; '.join(dependencies), 'estado': state, 'observaciones': 'Análisis estático; coincidencia no prueba ejecución. Tablas indirectas y llamadas dinámicas requieren revisión.'})
    for c in calls:
        matches = [r for r in public if r['method'] == c['method'] and normalized(r['url']) == normalized(c['url'])]
        if not matches:
            add(programa='CC/PSA/RHF compartido o condicional', **{'componente frontend': rel(c['path'], c['line']), 'método HTTP': c['method'], 'endpoint': c['url'], 'servicio': 'orquestador', 'estado': 'sin_coincidencia_literal_revisar', 'observaciones': 'No se encontró coincidencia literal normalizada; puede depender de método o ruta dinámicos, helper, parámetros o fallback 501. No es confirmación de endpoint inexistente.'})
    # Tablas declaradas y funciones de reglas: relaciones indirectas no inferidas.
    for service in SERVICES:
        model_path = ROOT / 'services' / service / 'app' / 'infraestructura' / 'modelos.py'
        if not model_path.exists():
            model_path = ROOT / 'services' / service / 'app' / 'modelos.py'
        if not model_path.exists(): continue
        for cls in parse(model_path).body:
            if isinstance(cls, ast.ClassDef) and cls.name in models(service):
                add(programa='CC/PSA/RHF o compartido; verificar alcance', servicio=service, **{'función backend': rel(model_path, cls.lineno) + ' ' + cls.name, 'persistencia': 'tabla ' + models(service)[cls.name] + '; base por configuración del servicio', 'estado': 'tabla_declarada', 'observaciones': 'Modelo declarado; uso real y migración no verificados.'})
    rules = {
        'general/acceso.py': ('puede_ver',),
        'api/dependencias.py': ('exigir_borrador',),
        'aplicacion/solicitudes.py': ('marcar_enviada',),
        'infraestructura/clientes/dictaminacion.py': ('resultados_permitidos',),
        'general/superficie_solicitud.py': ('limite_superficie', 'numero_superficie'),
        'general/requisitos_documentales.py': ('requisitos_documentales',),
        'general/informe_visita.py': ('validar',),
    }
    for filename, names in rules.items():
        path = ROOT / 'services/expediente-digital/app' / filename
        for fn in parse(path).body:
            if isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)) and fn.name in names:
                add(programa='CC/PSA/RHF compartido o condicional', servicio='expediente-digital', **{'función backend': rel(path, fn.lineno) + ' ' + fn.name, 'estado': 'regla_identificada_estaticamente', 'observaciones': 'Función de regla o validación; revisar condiciones, llamadores y programas aplicables.'})
    # Asignaciones explícitas de estado en funciones; no se infiere el estado previo.
    app = ROOT / 'services/expediente-digital/app'
    for path in sorted(r for r in app.rglob('*.py') if '__pycache__' not in r.parts):
        for fn in parse(path).body:
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)): continue
            for node in ast.walk(fn):
                if not isinstance(node, ast.Assign): continue
                for target in node.targets:
                    if isinstance(target, ast.Attribute) and target.attr == 'estado' and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
                        add(programa='CC/PSA/RHF compartido o condicional', servicio='expediente-digital', **{'función backend': f'{rel(path, node.lineno)} {fn.name}', 'persistencia': 'estado de entidad; tipo y tabla deben verificarse', 'estado': 'asignacion_estado_estatica', 'observaciones': f"Asigna estado={node.value.value!r}; origen, condiciones, entidad y ejecución requieren verificación."})
    for i, row in enumerate(rows, 1): row['ID'] = f'ARQ-{i:04d}'
    return rows


def write_inventory(path):
    rows = inventory()
    with Path(path).open('w', encoding='utf-8', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    return rows
