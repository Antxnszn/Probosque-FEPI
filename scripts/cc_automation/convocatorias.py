"""Fill a local CC test call through the visible Playwright UI."""
import argparse
import json
import os
from datetime import date, timedelta
from getpass import getpass
from pathlib import Path
from urllib.parse import urlparse
from urllib.request import urlopen
from shutil import copyfileobj
from tempfile import NamedTemporaryFile

from pypdf import PdfReader, PdfWriter

from playwright.sync_api import sync_playwright, expect

BASE = 'http://localhost:8080'
API = '/api/tramite/v1'
ROOT = Path(__file__).resolve().parents[1]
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


def is_cc(row):
    return any((p.get('clave') if isinstance(p, dict) else p) == 'CC' for p in row.get('programas', []))


def informar_flujo(estado, convocatoria=None, detalle=''):
    destino = os.environ.get('CC_FLUJO_CONVOCATORIA_RESULTADO')
    if destino:
        Path(destino).write_text(json.dumps({'estado': estado, 'convocatoria': convocatoria, 'detalle': detalle}, ensure_ascii=False, indent=2), encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--convocatoria', default=DOCS / 'Convocatoria2026.pdf')
    parser.add_argument('--reglas', default=DOCS / 'ROCapturandoCarbono2026.pdf')
    parser.add_argument('--gaceta', type=Path, help='Gaceta local de 224 páginas; alternativa a la descarga')
    parser.add_argument('--anexo', action='append', default=[], help='PDF original de material; repetible')
    parser.add_argument('--inicio', type=date.fromisoformat)
    parser.add_argument('--fin', type=date.fromisoformat)
    parser.add_argument('--requisitos', type=Path, help='TXT revisado, un requisito por línea')
    args = parser.parse_args()
    convocatoria, reglas = prepare_documents(args.convocatoria, args.reglas, args.gaceta)
    anexos = [pdf_path(p) for p in args.anexo]
    if len(set([convocatoria, reglas, *anexos])) != 2 + len(anexos):
        raise SystemExit('No se permite repetir el mismo archivo como documento o anexo.')
    requisitos = args.requisitos.read_text(encoding='utf-8').strip() if args.requisitos else ''
    print('Comprueba que los PDFs sean originales y correspondan al ejercicio 2026:')
    for path in [convocatoria, reglas, *anexos]:
        print('  ', path)
    if input('¿Documentos originales revisados? [s/N]: ').strip().lower() != 's':
        informar_flujo('CANCELADO', detalle='Documentos no confirmados por la persona usuaria.')
        return
    from cc_automation.credenciales import CredencialesLocales
    password = CredencialesLocales.password()
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=False, slow_mo=300)
        page = browser.new_page(viewport={'width': 1440, 'height': 1000})
        try:
            login(page, 'convocatorias@example.test', password)
            rows = api_get(page, '/convocatorias')
            existing = [row for row in rows if is_cc(row) or row.get('titulo') == TITLE]
            if existing:
                for row in existing:
                    print(f"[EXISTENTE] ID={row['id']} | {row['titulo']} | {row['estado']}")
                print('No se crea ni modifica otra convocatoria CC. Revisa la existente.')
                page.goto(BASE + '/tramite/convocatorias')
                input('Enter para cerrar el navegador: ')
                abiertas = [row for row in existing if is_cc(row) and row.get('estado') == 'publicada' and row.get('lectura') == 'Recepción abierta']
                informar_flujo('LISTA' if len(abiertas) == 1 else 'BLOCKED', abiertas[0] if len(abiertas) == 1 else None, f'{len(abiertas)} convocatorias CC abiertas')
                return
            operation_date = date.fromisoformat(api_get(page, '/fecha-operacion')['valor'])
            start = args.inicio or operation_date
            end = args.fin or (start + timedelta(days=30))
            if end < start:
                raise ValueError('Fin de recepción anterior al inicio.')
            print(f'Fecha de operación: {operation_date}; recepción de prueba: {start} a {end}')
            if not start <= operation_date <= end:
                print('AVISO: la recepción no estará abierta en la fecha de operación.')
            page.goto(BASE + '/tramite/convocatorias/nueva')
            expect(page.get_by_role('heading', name='Nueva convocatoria', exact=True)).to_be_visible()
            form = page.locator('#form-convocatoria')
            form.locator('[name="titulo"]').fill(TITLE)
            form.locator('[name="texto"]').fill(TEXT)
            form.locator('[name="vigencia_inicio"]').fill(start.isoformat())
            form.locator('[name="vigencia_fin"]').fill(end.isoformat())
            program = form.get_by_label('Capturando Carbono', exact=True)
            program.check()
            # develop uses checkboxes; the local screenshot uses radio buttons.
            for option in form.locator('input[name="programa"][type="checkbox"]').all():
                if option.is_checked() and option.evaluate('(e) => e !== null && !e.closest("label")?.textContent.includes("Capturando Carbono")'):
                    option.uncheck()
            form.locator('input[name="pdf"]').set_input_files(str(convocatoria))
            form.locator('input[name="reglas"]').set_input_files(str(reglas))
            req = form.get_by_label('Nombres de documentos requeridos, uno por línea', exact=True)
            if req.count():
                if requisitos:
                    req.fill(requisitos)
                else:
                    print('AVISO: completa manualmente los requisitos desde los originales antes de publicar.')
            for path in anexos:
                form.get_by_role('button', name='Agregar anexo', exact=True).click()
                name = form.get_by_placeholder('Nombre del anexo').last
                name.fill(path.stem)
                group = name.locator('..')
                group.locator('select').nth(0).select_option('material')
                group.locator('select').nth(1).select_option('CC')
                group.locator('input[type="file"]').set_input_files(str(path))
            expect(program).to_be_checked()
            print('\nFormulario lleno. Revisa los datos y guarda o publica MANUALMENTE en el navegador.')
            input('Cuando termines, pulsa Enter aquí para verificar en el sistema: ')
            rows = api_get(page, '/convocatorias')
            found = [row for row in rows if is_cc(row)]
            if not found:
                informar_flujo('BLOCKED', detalle='No se guardó una convocatoria CC.')
                print('[PENDIENTE] No se ha guardado una convocatoria CC.')
            elif len(found) != 1:
                informar_flujo('BLOCKED', detalle=f'{len(found)} convocatorias CC encontradas.')
                print(f'[ERROR] Hay {len(found)} convocatorias CC; revisa duplicados.')
            else:
                row = found[0]
                lista = row.get('estado') == 'publicada' and row.get('lectura') == 'Recepción abierta' and row.get('tiene_pdf') and row.get('tiene_reglas')
                informar_flujo('LISTA' if lista else 'BLOCKED', row, 'Convocatoria CC publicada y abierta' if lista else 'Convocatoria no abierta o documentos pendientes')
                print(f"ID={row['id']} | {row['estado']} | {row.get('lectura')}")
                print(f"PDF: {row.get('tiene_pdf')} | Reglas: {row.get('tiene_reglas')} | Anexos: {len(row.get('anexos') or [])}")
                print(f"Recepción: {row.get('vigencia_inicio')} a {row.get('vigencia_fin')}")
                if not row.get('tiene_pdf') or not row.get('tiene_reglas'):
                    print('[ERROR] Falta verificar la carga de uno o ambos documentos.')
        finally:
            browser.close()


if __name__ == '__main__':
    main()
