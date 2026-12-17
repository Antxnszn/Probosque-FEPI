"""Comprobaciones estáticas sin red, base de datos ni escritura del sistema."""
import csv
from collections import Counter
from pathlib import Path

from framework.architecture import FIELDS, ROOT, backend_routes, frontend_calls, inventory, mounted_modules, normalized


def test_inventario_es_reproducible_y_tiene_esquema():
    with (ROOT / 'auditoria/inventario_arquitectura.csv').open(encoding='utf-8', newline='') as file:
        reader = csv.DictReader(file)
        assert reader.fieldnames == FIELDS
        assert list(reader) == inventory(), 'Regenerar inventario y revisar los cambios estructurales'


def test_rutas_publicas_basicas_del_tramite():
    routes = {(r['method'], normalized(r['url'])) for r in backend_routes() if r['service'] == 'orquestador' and r['active']}
    for method, route in [('GET', '/api/tramite/v1/convocatorias'), ('GET', '/api/tramite/v1/solicitudes'), ('POST', '/api/tramite/v1/solicitudes')]:
        assert (method, normalized(route)) in routes


def test_conexiones_literales_representativas():
    calls = {(c['method'], normalized(c['url'])) for c in frontend_calls()}
    routes = {(r['method'], normalized(r['url'])) for r in backend_routes() if r['service'] == 'orquestador' and r['active']}
    assert ('GET', '/api/tramite/v1/convocatorias') in calls & routes
    assert ('GET', '/api/tramite/v1/solicitudes') in calls & routes


def test_montajes_principales_y_modulos_no_montados():
    assert {'tramite', 'convocatorias_proxy', 'solicitudes_proxy'} <= mounted_modules('orquestador')
    assert {'solicitudes', 'comite', 'formalizacion', 'cierre'} <= mounted_modules('expediente-digital')
    for service in ('dictaminacion', 'formalizacion-seguimiento', 'metricas-cierre'):
        assert 'negocio' not in mounted_modules(service), 'Revisar inventario: cambió el montaje de negocio'


def test_metodo_y_parametros_no_se_confunden():
    assert normalized('/solicitudes/${fila.id}/archivos/${fila.contrato?.id}?x=1') == '/solicitudes/{param}/archivos/{param}'
    counts = Counter(row['estado'] for row in inventory())
    assert counts['declarado_no_montado'] > 0
    assert counts['coincidencia_estatica_frontend'] > 0
