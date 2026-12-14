"""Prueba visual del paso Solicitante de CC, sin guardar ni enviar solicitudes."""
import argparse
import json
import re
from getpass import getpass
from pathlib import Path
from urllib.parse import urlencode, urlparse

from playwright.sync_api import expect, sync_playwright

BASE = 'http://localhost:8080'
API = '/api/tramite/v1'
EMAIL = 'solicitante01@example.test'
ROOT = Path(__file__).resolve().parents[2]

# Nombres y denominaciones ficticios, exclusivos del entorno de pruebas.
CASOS = {
    'propietario': {
        'tipo': 'Propietario', 'denominacion': '',
        'titular': ('Adrián', 'Prueba', 'Forestal'),
        'segunda': ('Elena', 'Prueba', 'Forestal'),
    },
    'poseedor': {
        'tipo': 'Poseedor', 'denominacion': '',
        'titular': ('Bruno', 'Prueba', 'Bosque'),
        'segunda': ('Clara', 'Prueba', 'Bosque'),
    },
    'otro': {
        'tipo': 'Otro', 'denominacion': '',
        'titular': ('Daniel', 'Prueba', 'Carbono'),
        'segunda': ('Eva', 'Prueba', 'Carbono'),
    },
    'sociedad': {
        'tipo': 'Sociedad', 'denominacion': 'Sociedad Forestal Ficticia CC TEST',
        'titular': ('Gabriel', 'Prueba', 'Pino'),
        'segunda': ('Helena', 'Prueba', 'Pino'),
    },
    'nucleo_agrario': {
        'tipo': 'Núcleo Agrario', 'denominacion': 'Núcleo Agrario Ficticio CC TEST',
        'titular': ('Iván', 'Prueba', 'Encino'),
        'secretaria': ('Julia', 'Prueba', 'Encino'),
        'tesoreria': ('Luis', 'Prueba', 'Encino'),
        'segunda': ('Marta', 'Prueba', 'Encino'),
    },
}
FILAS = {
    'titular': 'Persona solicitante / Presidente(a)',
    'secretaria': 'Secretario(a)',
    'tesoreria': 'Tesorero(a)',
    'segunda': 'Segunda persona beneficiaria',
}
COLUMNAS = ('Nombre', 'Primer apellido', 'Segundo apellido')
GRUPOS = {
    '1': 'Grupos de mujeres y/o pueblos indígenas',
    '2': 'Personas que se autoreconocen como afromexicanas',
    '3': 'Personas con enfermedades crónico degenerativas',
    '4': 'Víctimas u ofendidas',
    '5': 'Repatriadas',
    '6': 'Mujeres cuidadoras de hijas e hijos de mujeres privadas de su libertad',
    '7': 'Ninguno',
}


def parse_grupos(value):
    keys = list(dict.fromkeys(part.strip() for part in value.split(',')))
    if not all(key in GRUPOS for key in keys):
        raise ValueError('Selecciona números del 1 al 7, separados por comas.')
    if '7' in keys and len(keys) > 1:
        raise ValueError('Ninguno no puede combinarse con otros grupos.')
    return keys


def elegir_grupos():
    print('\n--- GRUPOS DE LA PERSONA SOLICITANTE ---')
    for key, label in GRUPOS.items():
        print(f'{key}. {label}')
    print('0. Cancelar')
    while True:
        value = input('Selecciona uno o varios grupos (ej. 1,3; Enter = Ninguno): ').strip() or '7'
        if value == '0':
            return None
        try:
            return parse_grupos(value)
        except ValueError as exc:
            print(exc)



def api_get(page, route):
    return page.evaluate('''async (route) => {
        const token = localStorage.getItem('fepi_tramite_token');
        const r = await fetch('/api/tramite/v1' + route, {
            headers: token ? {Authorization: 'Bearer ' + token} : {}
        });
        if (!r.ok) throw new Error('HTTP ' + r.status);
        return await r.json();
    }''', route)


def login(page, email, password):
    page.goto(BASE + '/tramite')
    page.get_by_role('heading', name='Soy solicitante', exact=True).click()
    page.get_by_role('button', name='Ya tengo cuenta', exact=True).click()
    page.locator('input[name="correo"]').fill(email)
    page.locator('input[name="password"]').fill(password)
    with page.expect_response(lambda r: r.request.method == 'POST' and urlparse(r.url).path == API + '/sesion') as pending:
        page.get_by_role('button', name='Entrar', exact=True).click()
    response = pending.value
    if not response.ok or response.json().get('clase') != 'solicitante':
        raise RuntimeError(f'Inicio de sesión de solicitante fallido: HTTP {response.status}')
    page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")


def find_convocatoria(page, requested_id=None, programa: str = 'CC'):
    from cc_automation.comun.cuentas_programa import CUENTAS_POR_PROGRAMA

    programa = programa.strip().upper()

    if programa not in CUENTAS_POR_PROGRAMA:
        raise ValueError(f'Programa no soportado: {programa}')

    rows = api_get(page, '/convocatorias')

    candidates = [
        row for row in rows
        if row.get('estado') == 'publicada'
        and row.get('lectura') == 'Recepción abierta'
        and any(
            (p.get('clave') if isinstance(p, dict) else p) == programa
            for p in row.get('programas', [])
        )
    ]

    if requested_id is not None:
        candidates = [
            row for row in candidates
            if row['id'] == requested_id
        ]

    if len(candidates) != 1:
        ids = [row['id'] for row in candidates]

        raise RuntimeError(
            f'Se requiere una convocatoria {programa} abierta e inequívoca. '
            f'IDs encontrados: {ids}. '
            'Usa --convocatoria-id si hay varias.'
        )

    return candidates[0]


def open_step(page, convocatoria_id: int, programa: str = 'CC'):
    from cc_automation.comun.cuentas_programa import CUENTAS_POR_PROGRAMA

    programa = programa.strip().upper()

    if programa not in CUENTAS_POR_PROGRAMA:
        raise ValueError(f'Programa no soportado: {programa}')

    query = urlencode({
        'convocatoria': convocatoria_id,
        'programa': programa
    })

    page.goto(f'{BASE}/tramite/solicitudes/nueva?{query}')

    card = page.locator('.form-card')

    expect(
        card.get_by_role('heading', name='Refrendos', exact=True)
    ).to_be_visible()

    card.get_by_role('radio', name='No', exact=True).check()

    card.get_by_role(
        'button',
        name='Siguiente',
        exact=True
    ).click()

    expect(
        card.get_by_role(
            'heading',
            name=re.compile(
                'Datos generales de la persona solicitante',
                re.I
            )
        )
    ).to_be_visible()

    return card


def row_fields(card, label):
    # Los aria-label del repositorio son la primera opción; la fila visual
    # y los placeholders permiten manejar variantes del frontend local.
    fields = [card.get_by_label(f'{col} de {label}', exact=True) for col in COLUMNAS]
    if all(f.count() == 1 for f in fields):
        return fields
    row = card.locator('.persona-fila, tr, [role="row"]').filter(
        has=card.get_by_text(label, exact=True)
    ).filter(has=card.get_by_placeholder('Nombre(s)', exact=True))
    if row.count() != 1:
        text = card.get_by_text(label, exact=True)
        expect(text).to_have_count(1)
        # Busca el ancestro más cercano con los tres inputs de la fila.
        row = text.locator('xpath=ancestor::*[count(.//input[@placeholder="Nombre(s)"])=1 and count(.//input[@placeholder="Primer apellido"])=1 and count(.//input[@placeholder="Segundo apellido"])=1][1]')
    expect(row).to_have_count(1)
    return [row.get_by_placeholder(placeholder, exact=True) for placeholder in
            ('Nombre(s)', 'Primer apellido', 'Segundo apellido')]


def denomination_field(card):
    field = card.get_by_label('Denominación o razón social', exact=True)
    if field.count() == 1:
        return field
    label = card.get_by_text('Denominación o razón social', exact=True)
    expect(label).to_have_count(1)
    return label.locator('xpath=ancestor-or-self::*[count(.//input)=1][1]').locator('input')


def fill_case(card, case, groups):
    radio = card.get_by_role('radio', name=case['tipo'], exact=True)
    radio.check()
    expect(radio).to_be_checked()
    errors = []

    def check_field(name, locator_factory, value):
        try:
            field = locator_factory()
            expect(field).to_have_count(1, timeout=3000)
            if value is None:
                expect(field).to_be_disabled(timeout=3000)
                expect(field).to_have_value('', timeout=3000)
                print(f'[BLOQUEADO OK] {name}', flush=True)
            else:
                expect(field).to_be_enabled(timeout=3000)
                field.fill(value, timeout=3000)
                expect(field).to_have_value(value, timeout=3000)
                print(f'[LLENADO] {name}: {value}', flush=True)
        except Exception as exc:
            errors.append(f'{name}: {exc}')
            print(f'[ERROR] {name}: {exc}', flush=True)

    check_field('Denominación o razón social', lambda: denomination_field(card), case['denominacion'] or None)
    for key, label in FILAS.items():
        values = case.get(key)
        for i, col in enumerate(COLUMNAS):
            check_field(f'{label} / {col}', lambda i=i, label=label: row_fields(card, label)[i],
                        values[i] if values is not None else None)

    power = card.get_by_role('checkbox', name='Utilizar carta poder', exact=True)
    try:
        if power.count() and power.is_visible():
            if power.is_enabled():
                power.uncheck()
            expect(power).not_to_be_checked(timeout=3000)
    except Exception as exc:
        errors.append(f'Carta poder: {exc}')

    # Elimina primero cualquier grupo que no corresponda al escenario.
    # Luego selecciona los solicitados; Ninguno es mutuamente excluyente.
    for selected in (False, True):
        for key, label in GRUPOS.items():
            if (key in groups) != selected:
                continue
            try:
                checkbox = card.get_by_role('checkbox', name=label, exact=True)
                expect(checkbox).to_have_count(1, timeout=3000)
                if selected:
                    checkbox.check(timeout=3000)
                elif checkbox.is_checked():
                    checkbox.uncheck(timeout=3000)
            except Exception as exc:
                errors.append(f'Grupo {label}: {exc}')
    for key, label in GRUPOS.items():
        try:
            checkbox = card.get_by_role('checkbox', name=label, exact=True)
            if key in groups:
                expect(checkbox).to_be_checked(timeout=3000)
                print(f'[GRUPO] {label}', flush=True)
            else:
                expect(checkbox).not_to_be_checked(timeout=3000)
        except Exception as exc:
            errors.append(f'Verificación grupo {label}: {exc}')
    if errors:
        raise RuntimeError('Validaciones fallidas:\n' + '\n'.join(errors))


def elegir_caso():
    opciones = list(CASOS)
    print("\n--- CAPTURANDO CARBONO: TIPO DE SOLICITANTE ---")
    for numero, clave in enumerate(opciones, 1):
        print(f"{numero}. {CASOS[clave]['tipo']}")
    print('0. Cancelar')
    while True:
        valor = input('Selecciona el caso a llenar [0-5]: ').strip()
        if valor == '0':
            return None
        if valor in [str(i) for i in range(1, len(opciones) + 1)]:
            return opciones[int(valor) - 1]
        print('Opción inválida. Selecciona un número del 0 al 5.')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--caso', choices=list(CASOS), help='Selecciona un caso directamente; si se omite, se muestra el menú interactivo.')
    parser.add_argument('--grupos', help='Números separados por comas: 1-6, o 7 para Ninguno. Si se omite, se pregunta.')
    parser.add_argument('--correo', default=EMAIL)
    parser.add_argument('--convocatoria-id', type=int)
    parser.add_argument('--sin-pausa', action='store_true', help='No esperar Enter al terminar')
    args = parser.parse_args()
    caso = args.caso or elegir_caso()
    if caso is None:
        print('Operación cancelada.')
        return
    try:
        groups = parse_grupos(args.grupos) if args.grupos is not None else elegir_grupos()
    except ValueError as exc:
        parser.error(str(exc))
    if groups is None:
        print('Operación cancelada.')
        return
    print(f"Caso seleccionado: {CASOS[caso]['tipo']}")
    print('Grupos de prueba: ' + '; '.join(GRUPOS[key] for key in groups))
    from cc_automation.comun.credenciales import CredencialesLocales
    password = CredencialesLocales.password()
    selected = [caso]
    evidence = ROOT / 'evidencias' / 'CC' / 'solicitante'
    evidence.mkdir(parents=True, exist_ok=True)
    results = []
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False, slow_mo=250)
        page = browser.new_page(viewport={'width': 1440, 'height': 1100})
        try:
            login(page, args.correo, password)
            convocatoria = find_convocatoria(page, args.convocatoria_id)
            print(f"Convocatoria: {convocatoria['titulo']} (ID {convocatoria['id']})")
            for case_key in selected:
                case = CASOS[case_key]
                print(f'\n[PRUEBA] {case["tipo"]}', flush=True)
                path = evidence / f'{case_key}.png'
                try:
                    # Nueva vista del formulario: no pulsamos Guardar borrador ni Enviar.
                    card = open_step(page, convocatoria['id'])
                    fill_case(card, case, groups)
                    card.screenshot(path=str(path))
                    results.append({'caso': case_key, 'grupos': [GRUPOS[key] for key in groups], 'estado': 'OK', 'evidencia': str(path)})
                    print(f'[OK] {case["tipo"]} | {path}', flush=True)
                except Exception as exc:
                    try:
                        page.screenshot(path=str(path), full_page=True)
                    except Exception:
                        pass
                    results.append({'caso': case_key, 'grupos': [GRUPOS[key] for key in groups], 'estado': 'ERROR', 'detalle': str(exc), 'evidencia': str(path) if path.exists() else None})
                    print(f'[ERROR] {case["tipo"]}: {exc}', flush=True)
            (evidence / f'{caso}.json').write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding='utf-8')
            passed = sum(r['estado'] == 'OK' for r in results)
            print(f'\nResultado: {passed}/{len(selected)} casos correctos.')
            print('El script no pulsa Guardar borrador ni Enviar. La pantalla del caso seleccionado queda disponible.')
            if not args.sin_pausa:
                input('Puedes revisar la pantalla o continuar manualmente. Enter para cerrar: ')
        finally:
            browser.close()
    if any(r['estado'] != 'OK' for r in results):
        raise SystemExit(1)


if __name__ == '__main__':
    main()
