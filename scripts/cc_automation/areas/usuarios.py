
import argparse
import json
import subprocess
from pathlib import Path
from getpass import getpass

from playwright.sync_api import sync_playwright, expect
from cc_automation.comun.cuentas_programa import CUENTAS_POR_PROGRAMA

BASE_URL = "http://localhost:8080"
ROOT = Path(__file__).resolve().parents[3]

PERSONAL = [
    ("Convocatorias", "convocatorias", ""),
    ("Delegación Toluca", "delegacion", "Toluca"),
    ("Delegación Naucalpan", "delegacion", "Naucalpan"),
    ("Coordinación", "coordinacion_delegaciones", ""),
    ("Unidad Jurídica", "unidad_juridica", ""),
    ("Área Técnica", "area_tecnica", ""),
    ("Comité", "comite", ""),
    ("Administración y Finanzas", "administracion_finanzas", ""),
    ("Seguimiento", "seguimiento", ""),
    ("Gestión documental", "gestion_documental", ""),
    ("UIPPE", "uippe", ""),
    ("Fiduciaria", "fiduciaria", ""),
    ("Órgano Interno de Control", "organo_control", ""),
]

DELEGATION_EMAILS = {
    "Toluca": "delegacion01",
    "Naucalpan": "delegacion02",
}


def get_existing_users():
    query = """
    SELECT COALESCE(json_agg(t), '[]'::json)
    FROM (
        SELECT correo, clase, puesto, delegacion, activo
        FROM cuenta
    ) t;
    """

    result = subprocess.run(
        [
            "docker", "compose",
            "-f", str(ROOT / "infra/docker-compose.yml"),
            "exec", "-T", "db",
            "psql", "-U", "probosque",
            "-d", "fepi_orquestador",
            "-X", "-A", "-t",
            "-v", "ON_ERROR_STOP=1",
            "-c", query,
        ],
        capture_output=True,
        text=True,
        check=True,
    )

    return {
        (user["clase"], user["correo"].lower()): user
        for user in json.loads(result.stdout)
    }


def submit_form(page, button, endpoint):
    with page.expect_response(
        lambda r: r.request.method == "POST"
        and r.url.endswith(endpoint)
    ) as response:
        page.get_by_role(
            "button", name=button, exact=True
        ).click()

    result = response.value

    if not result.ok:
        raise RuntimeError(
            f"HTTP {result.status}: {result.text()}"
        )

    return result.json()

def create_admin(page, email, password):
    page.goto(f"{BASE_URL}/tramite")

    page.get_by_role(
        "heading", name="Cuenta de arranque", exact=True
    ).click()

    page.locator('input[name="nombre"]').fill("Administrador Test")
    page.locator('input[name="correo"]').fill(email)
    page.locator('input[name="password"]').fill(password)

    session = submit_form(
        page, "Crear cuenta", "/cuentas/super-admin"
    )

    if session["puesto"] != "super_admin":
        raise RuntimeError("No se creó el superadministrador")

    expect(
        page.get_by_role("main").get_by_role(
            "link", name="Nueva cuenta", exact=True
        )
    ).to_be_visible(timeout=10000)

    print(f"[CREADO] Administrador: {email}")

def login_admin(page, email, password):
    page.goto(f"{BASE_URL}/tramite")

    page.get_by_role(
        "heading", name="Soy personal", exact=True
    ).click()

    page.locator('input[name="correo"]').fill(email)
    page.locator('input[name="password"]').fill(password)

    session = submit_form(page, "Entrar", "/sesion")

    if session["puesto"] != "super_admin":
        raise RuntimeError("Se requiere superadministrador")

    expect(
        page.get_by_role("main").get_by_role(
            "link", name="Nueva cuenta", exact=True
        )
    ).to_be_visible(timeout=10000)


def create_staff(page, name, email, password, role, delegation):
    page.goto(f"{BASE_URL}/tramite")

    page.get_by_role("main").get_by_role(
        "link", name="Nueva cuenta", exact=True
    ).click()

    page.locator('input[name="nombre"]').fill(name)
    page.locator('input[name="correo"]').fill(email)
    page.locator('input[name="password"]').fill(password)
    page.locator('select[name="puesto"]').select_option(role)

    if delegation:
        page.locator(
            'select[name="delegacion"]'
        ).select_option(delegation)

    submit_form(page, "Crear cuenta", "/cuentas")

    expect(
        page.get_by_text("La cuenta quedó creada.", exact=True)
    ).to_be_visible()


def create_applicant(browser, name, email, password):
    page = browser.new_page()

    try:
        page.goto(f"{BASE_URL}/tramite")

        page.get_by_role(
            "heading", name="Soy solicitante", exact=True
        ).click()

        page.locator('input[name="nombre"]').fill(name)
        page.locator('input[name="correo"]').fill(email)
        page.locator('input[name="password"]').fill(password)

        submit_form(
            page, "Crear cuenta", "/cuentas/solicitante"
        )
    finally:
        page.close()


def main():
    parser = argparse.ArgumentParser(
        description='Crear y verificar cuentas ficticias locales.'
    )

    grupo = parser.add_mutually_exclusive_group()

    grupo.add_argument(
        '--solo-cc',
        action='store_true',
        help='Crear únicamente los cinco solicitantes CC'
    )

    grupo.add_argument(
        '--programa',
        type=str.upper,
        choices=sorted(CUENTAS_POR_PROGRAMA),
        help='Crear únicamente los solicitantes del programa seleccionado'
    )

    args = parser.parse_args()

    programa = args.programa or 'CC'
    solo_solicitantes = args.solo_cc or args.programa is not None

    cuentas_programa = CUENTAS_POR_PROGRAMA[programa]

    admin_email = 'arranque@example.test'

    from cc_automation.comun.credenciales import CredencialesLocales

    password = CredencialesLocales.password()
    admin_password = password

    if len(password) < 8:
        raise ValueError(
            'La contraseña requiere mínimo 8 caracteres'
        )

    existing = get_existing_users()

    created = []
    skipped = []
    conflicts = []
    expected = {}

    print('\n--- CREACIÓN DE USUARIOS ---')
    print(f'Programa: {programa}')
    print(f'Usuarios registrados: {len(existing)}')
    print(f'Solicitantes objetivo: {len(cuentas_programa)}')
    print(f'Crear personal: {"No" if solo_solicitantes else "Sí"}\n')

    with sync_playwright() as playwright:

        browser = playwright.chromium.launch(
            headless=False,
            slow_mo=350,
        )

        try:
            # ==========================================
            # ADMINISTRADOR Y PERSONAL INSTITUCIONAL
            # ==========================================

            if not solo_solicitantes:

                page = browser.new_page()

                admin_exists = any(
                    user['puesto'] == 'super_admin'
                    for user in existing.values()
                )

                if admin_exists:
                    login_admin(
                        page,
                        admin_email,
                        admin_password
                    )
                else:
                    create_admin(
                        page,
                        admin_email,
                        admin_password
                    )

                for name, role, delegation in PERSONAL:

                    username = DELEGATION_EMAILS.get(
                        delegation, role
                    )

                    email = f'{username}@example.test'
                    key = ('personal', email)

                    expected[key] = (
                        role,
                        delegation or None
                    )

                    if key in existing:

                        user = existing[key]

                        if (
                            user['puesto'] != role
                            or user['delegacion'] != (delegation or None)
                            or not user['activo']
                        ):
                            print(f'[CONFLICTO] {email}')
                            conflicts.append(email)
                        else:
                            print(f'[EXISTENTE] {email}')
                            skipped.append(email)

                        continue

                    create_staff(
                        page,
                        name,
                        email,
                        password,
                        role,
                        delegation
                    )

                    created.append(email)
                    print(f'[CREADO] {email}')

                page.close()

            # ==========================================
            # SOLICITANTES DEL PROGRAMA
            # ==========================================

            for cuenta in cuentas_programa:

                email = cuenta.correo.lower()
                key = ('solicitante', email)

                expected[key] = (None, None)

                if key in existing:

                    user = existing[key]

                    if (
                        user['activo']
                        and user['puesto'] is None
                        and user['delegacion'] is None
                    ):
                        print(f'[EXISTENTE] {email}')
                        skipped.append(email)
                    else:
                        print(f'[CONFLICTO] {email}')
                        conflicts.append(email)

                    continue

                create_applicant(
                    browser,
                    cuenta.nombre,
                    email,
                    password,
                )

                created.append(email)
                print(f'[CREADO] {email}')

        finally:
            browser.close()

    # ==============================================
    # VERIFICACIÓN FINAL
    # ==============================================

    final_users = get_existing_users()

    print('\n--- VERIFICACIÓN FINAL ---')

    valid = 0

    for key, (role, delegation) in expected.items():

        user = final_users.get(key)

        if (
            user
            and user['activo']
            and user['puesto'] == role
            and user['delegacion'] == delegation
        ):
            print(f'[OK] {key[1]}')
            valid += 1
        else:
            print(f'[ERROR] {key[1]}')

    # ==============================================
    # DISTRIBUCIÓN POR PROGRAMA
    # ==============================================

    print('\n--- SOLICITANTES POR PROGRAMA ---')

    total_programas = 0

    for clave, cuentas in CUENTAS_POR_PROGRAMA.items():

        cantidad = sum(
            1 for cuenta in cuentas
            if (
                final_users.get(
                    ('solicitante', cuenta.correo.lower()), {}
                ).get('activo') is True
            )
        )

        total_programas += cantidad

        print(f'{clave}: {cantidad}/{len(cuentas)}')

    # ==============================================
    # RESUMEN
    # ==============================================

    print('\n--- RESUMEN ---')

    print(f'Programa:               {programa}')
    print(f'Creados:                {len(created)}')
    print(f'Preexistentes:          {len(skipped)}')
    print(f'Conflictos:             {len(conflicts)}')
    print(f'Verificados:            {valid}/{len(expected)}')
    print(f'Solicitantes programas: {total_programas}')
    print(f'Total usuarios en BD:   {len(final_users)}')

    print('\nLas contraseñas no se muestran en pantalla.')

    if conflicts or valid != len(expected):
        raise SystemExit(1)


if __name__ == "__main__":
    main()

