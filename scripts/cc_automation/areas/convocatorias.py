"""Preparar convocatorias de prueba locales por programa mediante Playwright."""
import argparse
import json
import os
from datetime import date, timedelta

from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen
from shutil import copyfileobj
from tempfile import NamedTemporaryFile

from pypdf import PdfReader, PdfWriter

from playwright.sync_api import sync_playwright, expect

BASE = 'http://localhost:8080'
API = '/api/tramite/v1'
ROOT = Path(__file__).resolve().parents[2]
DOCUMENTS = ROOT / 'documentos'
DOCS = DOCUMENTS / 'CC'
GAZETTE = DOCUMENTS / 'Gaceta2026.pdf'
GAZETTE_URL = (
    'https://dateas.s3.eu-west-2.amazonaws.com/'
    'periodico-oficial-edo-mexico-seccion-primera/2026/01/'
    'periodico-oficial-edo-mexico-seccion-primera-2026-01-27.pdf'
)
PDF_RANGES = {
    DOCS / 'Convocatoria2026.pdf': (11, 22),
    DOCS / 'ROCapturandoCarbono2026.pdf': (63, 81),
}
TITLE = 'Capturando Carbono 2026 — Prueba funcional'
TEXT = ('Convocatoria de prueba local del programa Capturando Carbono, ejercicio 2026. '
        'Dirigida a personas propietarias o poseedoras de predios forestales elegibles, '
        'con plantaciones forestales comerciales o reforestaciones. Los requisitos y '
        'condiciones se consultan en la convocatoria y las reglas de operación originales adjuntas. '
        'Las fechas de recepción configuradas corresponden al entorno de pruebas.')



PROGRAMAS = {
    'CC': {
        'nombre': 'Capturando Carbono',
        'titulo': TITLE,
        'texto': TEXT,
        'convocatoria': DOCS / 'Convocatoria2026.pdf',
        'reglas': DOCS / 'ROCapturandoCarbono2026.pdf',
    },
    'PSA': {
        'nombre': 'Pago por Servicios Ambientales Hidrológicos',
        'titulo': 'Pago por Servicios Ambientales Hidrológicos 2026 — Prueba funcional',
        'texto': (
            'Convocatoria de prueba local del Programa Pago por Servicios '
            'Ambientales Hidrológicos del Estado de México, ejercicio 2026. '
            'Los requisitos y criterios se consultan en la convocatoria y '
            'las reglas de operación adjuntas. Las fechas de recepción '
            'corresponden exclusivamente al entorno de pruebas.'
        ),
        'convocatoria': DOCUMENTS / 'PSA' / 'Convocatoria2026.pdf',
        'reglas': DOCUMENTS / 'PSA' / 'ROPagoServiciosAmbientales2026.pdf',
    },
}

# Las páginas son las impresas en la Gaceta (también posición PDF, 1-based).
# La convocatoria original es conjunta; las reglas son específicas por programa.
for clave, nombre, archivo, paginas in (
    ('RHF', 'Restauración Hidrológico-Forestal', 'RORestauracionHidrologicoForestal2026.pdf', (44, 62)),
    ('PS', 'Plantaciones Sustentables', 'ROPlantacionesSustentables2026.pdf', (82, 101)),
    ('MFS', 'Manejo Forestal Sustentable', 'ROManejoForestalSustentable2026.pdf', (102, 129)),
):
    carpeta = DOCUMENTS / clave
    PROGRAMAS[clave] = {
        'nombre': nombre,
        'titulo': f'{nombre} 2026 — Prueba funcional',
        'texto': (
            f'Convocatoria de prueba local del programa {nombre}, ejercicio 2026. '
            'Los requisitos y criterios se consultan en la convocatoria y '
            'las reglas de operación originales adjuntas. Las fechas de recepción '
            'corresponden exclusivamente al entorno de pruebas.'
        ),
        'convocatoria': carpeta / 'Convocatoria2026.pdf',
        'reglas': carpeta / archivo,
    }
    PDF_RANGES[PROGRAMAS[clave]['convocatoria']] = (11, 22)
    PDF_RANGES[PROGRAMAS[clave]['reglas']] = paginas

PDF_RANGES.update({
    PROGRAMAS['PSA']['convocatoria']: (11, 22),
    PROGRAMAS['PSA']['reglas']: (23, 43),
})



def pdf_path(value):
    path = Path(value).expanduser().resolve()
    if not path.is_file():
        raise SystemExit(f'No existe el archivo: {path}')
    with path.open('rb') as f:
        if f.read(5) != b'%PDF-':
            raise SystemExit(f'El archivo no tiene cabecera PDF: {path}')
    return path


def validate_gazette(path):
    reader = PdfReader(pdf_path(path))
    if len(reader.pages) != 224:
        raise ValueError(f'Gaceta inesperada: {len(reader.pages)} páginas; se esperaban 224.')
    return reader


def download_gazette():
    DOCUMENTS.mkdir(parents=True, exist_ok=True)
    temporary = None
    try:
        print(f'[DESCARGA] {GAZETTE_URL}')
        with NamedTemporaryFile(dir=DOCUMENTS, suffix='.pdf', delete=False) as output:
            temporary = Path(output.name)
            with urlopen(GAZETTE_URL, timeout=60) as response:
                copyfileobj(response, output)
        validate_gazette(temporary)
        temporary.replace(GAZETTE)
        print(f'[OK] {GAZETTE}')
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)


def prepare_documents(convocatoria, reglas, gazette=None):
    requested = [Path(p).expanduser().resolve() for p in (convocatoria, reglas)]
    missing = [p for p in requested if not p.exists()]
    for path in missing:
        if path not in PDF_RANGES:
            raise SystemExit(f'No existe el archivo personalizado: {path}')
    if missing:
        source = Path(gazette).expanduser().resolve() if gazette else GAZETTE
        if not source.exists() and gazette is None:
            try:
                download_gazette()
            except Exception as exc:
                raise SystemExit(f'No se pudo descargar la Gaceta: {exc}\n'
                                 f'Descárgala manualmente en {GAZETTE} y vuelve a ejecutar.') from exc
        reader = validate_gazette(source)
        for path in missing:
            start, end = PDF_RANGES[path]
            path.parent.mkdir(parents=True, exist_ok=True)
            writer = PdfWriter()
            for i in range(start - 1, end):
                writer.add_page(reader.pages[i])
            temporary = None
            try:
                with NamedTemporaryFile(dir=path.parent, suffix='.pdf', delete=False) as output:
                    temporary = Path(output.name)
                    writer.write(output)
                if len(PdfReader(temporary).pages) != end - start + 1:
                    raise ValueError(f'Extracción incompleta: {path.name}')
                temporary.replace(path)
            finally:
                if temporary is not None:
                    temporary.unlink(missing_ok=True)
            print(f'[EXTRAÍDO] {path} — páginas {start}–{end}')
    for path in requested:
        pdf_path(path)
        # Do not overwrite previously downloaded originals or user-supplied PDFs.
        if path not in missing:
            print(f'[EXISTENTE] {path}')
    return tuple(requested)


def api_get(page, route):
    result = page.evaluate('''async (route) => {
        const token = localStorage.getItem('fepi_tramite_token');
        const response = await fetch('/api/tramite/v1' + route, {
            headers: token ? {Authorization: 'Bearer ' + token} : {}
        });
        if (!response.ok) throw new Error('HTTP ' + response.status + ': ' + await response.text());
        return await response.json();
    }''', route)
    return result


def login(page, email, password):
    page.goto(BASE + '/tramite')
    page.get_by_role('heading', name='Soy personal', exact=True).click()
    page.locator('input[name="correo"]').fill(email)
    page.locator('input[name="password"]').fill(password)
    with page.expect_response(lambda r: r.request.method == 'POST' and urlparse(r.url).path == API + '/sesion') as pending:
        page.get_by_role('button', name='Entrar', exact=True).click()
    response = pending.value
    if not response.ok:
        raise RuntimeError(f'Inicio de sesión fallido: HTTP {response.status}')
    if response.json().get('puesto') != 'convocatorias':
        raise RuntimeError('La cuenta no tiene el puesto convocatorias.')
    page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")

def is_programa(row, programa: str = 'CC') -> bool:
    return any(
        (p.get('clave') if isinstance(p, dict) else p) == programa
        for p in (row.get('programas') or [])
    )


def is_cc(row):
    return is_programa(row, 'CC')


def es_exclusiva(row, programa: str) -> bool:
    claves = [
        p.get('clave') if isinstance(p, dict) else p
        for p in (row.get('programas') or [])
    ]
    return claves == [programa]


def esta_lista(row, programa: str) -> bool:
    return bool(
        es_exclusiva(row, programa)
        and row.get('id')
        and row.get('estado') == 'publicada'
        and row.get('lectura') == 'Recepción abierta'
        and row.get('tiene_pdf')
        and row.get('tiene_reglas')
    )


def informar_flujo(estado, convocatoria=None, detalle='', *, programa='CC'):
    destino = os.environ.get(f'{programa}_FLUJO_CONVOCATORIA_RESULTADO')
    if destino:
        Path(destino).write_text(json.dumps({
            'programa': programa,
            'estado': estado,
            'convocatoria': convocatoria,
            'detalle': detalle,
        }, ensure_ascii=False, indent=2), encoding='utf-8')


def verificar_convocatoria(row, programa: str) -> bool:
    lista = esta_lista(row, programa)
    detalle = (
        f'Convocatoria {programa} publicada, abierta y con documentos.'
        if lista else
        f'Convocatoria {programa} no abierta, no exclusiva o sin documentos.'
    )

    print(f"ID={row['id']} | {row['estado']} | {row.get('lectura')}")
    print(f"PDF: {row.get('tiene_pdf')} | Reglas: {row.get('tiene_reglas')}")
    print(f"Recepción: {row.get('vigencia_inicio')} a {row.get('vigencia_fin')}")
    print(f'[{"LISTA" if lista else "BLOCKED"}] {detalle}')
    informar_flujo('LISTA' if lista else 'BLOCKED', row, detalle, programa=programa)
    return lista


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--programa', type=str.upper, choices=sorted(PROGRAMAS), default='CC')
    parser.add_argument('--convocatoria-id', type=int, help='Reutilizar una convocatoria existente del programa')
    parser.add_argument('--convocatoria', type=Path)
    parser.add_argument('--reglas', type=Path)
    parser.add_argument('--gaceta', type=Path, help='Gaceta local de 224 páginas')
    parser.add_argument('--anexo', action='append', default=[], help='PDF original de material; repetible')
    parser.add_argument('--inicio', type=date.fromisoformat)
    parser.add_argument('--fin', type=date.fromisoformat)
    parser.add_argument('--requisitos', type=Path, help='TXT revisado, un requisito por línea')
    args = parser.parse_args()

    programa = args.programa
    config = PROGRAMAS[programa]
    if args.convocatoria_id is not None and args.convocatoria_id <= 0:
        parser.error('--convocatoria-id debe ser positivo.')

    def bloquear(detalle):
        informar_flujo('BLOCKED', detalle=detalle, programa=programa)
        raise SystemExit(detalle)

    from cc_automation.comun.credenciales import CredencialesLocales
    password = CredencialesLocales.password()

    print(f'--- CONVOCATORIAS: {programa} ---')

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False, slow_mo=300)
        page = browser.new_page(viewport={'width': 1440, 'height': 1000})

        try:
            login(page, 'convocatorias@example.test', password)
            rows = api_get(page, '/convocatorias')
            propias = [row for row in rows if is_programa(row, programa)]
            mismo_titulo = [row for row in rows if row.get('titulo') == config['titulo']]

            if args.convocatoria_id is not None:
                elegidas = [
                    row for row in propias
                    if row.get('id') == args.convocatoria_id
                    and es_exclusiva(row, programa)
                ]
                if len(elegidas) != 1:
                    bloquear(f'El ID indicado no identifica una convocatoria exclusiva de {programa}.')
                if not verificar_convocatoria(elegidas[0], programa):
                    raise SystemExit(1)
                return

            if mismo_titulo or propias:
                for row in propias:
                    print(f"[EXISTENTE] ID={row['id']} | {row['titulo']} | {row['estado']}")

                elegidas = [row for row in mismo_titulo if es_exclusiva(row, programa)]
                if len(elegidas) != 1 or len(mismo_titulo) != 1:
                    bloquear(
                        f'Hay convocatorias existentes de {programa} o un título en conflicto. '
                        'No se creará ni editará ninguna. Usa --convocatoria-id para seleccionar '
                        'explícitamente una convocatoria del programa.'
                    )

                if not verificar_convocatoria(elegidas[0], programa):
                    raise SystemExit(1)
                return

            # Validar rutas antes de extraer documentos para no generar archivos
            # de otros programas por una selección accidental.
            rutas = [Path(p).expanduser().resolve() for p in (
                args.convocatoria or config['convocatoria'],
                args.reglas or config['reglas'],
                *args.anexo,
            )]
            otros = {
                Path(config_otro[tipo]).resolve()
                for clave, config_otro in PROGRAMAS.items()
                if clave != programa
                for tipo in ('convocatoria', 'reglas')
            }
            if any(ruta in otros for ruta in rutas):
                bloquear('Las rutas corresponden al directorio de otro programa.')
            if len(set(rutas)) != len(rutas):
                bloquear('No se permite repetir el mismo archivo como documento o anexo.')
            try:
                convocatoria, reglas = prepare_documents(rutas[0], rutas[1], args.gaceta)
                anexos = [pdf_path(p) for p in rutas[2:]]
            except SystemExit as exc:
                bloquear(str(exc))

            requisitos = args.requisitos.read_text(encoding='utf-8').strip() if args.requisitos else ''

            print(f'Comprueba que los PDF correspondan al programa {programa}, ejercicio 2026:')
            for path in [convocatoria, reglas, *anexos]:
                print('   ', path)

            if input('¿Documentos originales revisados? [s/N]: ').strip().lower() != 's':
                informar_flujo('CANCELADO', detalle='Documentos no confirmados.', programa=programa)
                return

            operation_date = date.fromisoformat(api_get(page, '/fecha-operacion')['valor'])
            start = args.inicio or operation_date
            end = args.fin or (start + timedelta(days=30))

            if end < start:
                bloquear('Fin de recepción anterior al inicio.')

            print(f'Fecha de operación: {operation_date}; recepción de prueba: {start} a {end}')

            if not start <= operation_date <= end:
                bloquear('La recepción no estará abierta en la fecha de operación.')

            rows = api_get(page, '/convocatorias')
            if any(is_programa(row, programa) or row.get('titulo') == config['titulo'] for row in rows):
                bloquear('Apareció una convocatoria existente durante la revisión. Repite para reutilizarla; no se creará otra.')
            ids_anteriores = {row['id'] for row in rows}

            page.goto(BASE + '/tramite/convocatorias/nueva')
            expect(page.get_by_role('heading', name='Nueva convocatoria', exact=True)).to_be_visible()

            form = page.locator('#form-convocatoria')
            form.locator('[name="titulo"]').fill(config['titulo'])
            form.locator('[name="texto"]').fill(config['texto'])
            form.locator('[name="vigencia_inicio"]').fill(start.isoformat())
            form.locator('[name="vigencia_fin"]').fill(end.isoformat())

            opcion = form.get_by_label(config['nombre'], exact=True)
            expect(opcion).to_have_count(1)
            expect(opcion).to_be_enabled()

            # Mantiene compatibilidad con la variante antigua de checkboxes.
            for checkbox in form.locator('input[name="programa"][type="checkbox"]').all():
                if checkbox.is_checked():
                    checkbox.uncheck()
            opcion.check()
            expect(opcion).to_be_checked()
            expect(form.locator('input[name="programa"]:checked')).to_have_count(1)

            form.locator('input[name="pdf"]').set_input_files(str(convocatoria))
            form.locator('input[name="reglas"]').set_input_files(str(reglas))

            req = form.get_by_label('Nombres de documentos requeridos, uno por línea', exact=True)
            if req.count():
                if requisitos:
                    req.fill(requisitos)
                else:
                    print('AVISO: revisa los requisitos desde los originales antes de publicar.')

            for path in anexos:
                form.get_by_role('button', name='Agregar anexo', exact=True).click()
                name = form.get_by_placeholder('Nombre del anexo').last
                name.fill(path.stem)
                group = name.locator('..')
                selects = group.locator('select')
                if selects.count() == 2:  # interfaz anterior: tipo y programa
                    selects.nth(0).select_option('material')
                    selects.nth(1).select_option(programa)
                elif selects.count() == 1:  # interfaz actual: tipo material implícito
                    selects.first.select_option(programa)
                else:
                    bloquear('Estructura de selección de anexo desconocida.')
                group.locator('input[type="file"]').set_input_files(str(path))

            print(f'Formulario {programa} lleno. Revisa y publica MANUALMENTE en el navegador.')
            input('Cuando termines, pulsa Enter para verificar en el sistema: ')

            rows = api_get(page, '/convocatorias')
            found = [
                row for row in rows
                if row.get('id') not in ids_anteriores
                and row.get('titulo') == config['titulo']
                and es_exclusiva(row, programa)
            ]

            if len(found) != 1:
                bloquear(f'Se encontraron {len(found)} convocatorias nuevas con el título y programa esperados.')

            if not verificar_convocatoria(found[0], programa):
                raise SystemExit(1)

        except Exception as exc:
            informar_flujo('BLOCKED', detalle=str(exc), programa=programa)
            raise

        finally:
            browser.close()


if __name__ == '__main__':
    main()
