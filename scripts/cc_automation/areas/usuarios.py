"""Idempotent creation of local accounts and additional test users."""
import argparse
import json
import subprocess
from pathlib import Path
from cc_automation.comun.cuentas_programa import (CUENTAS_POR_PROGRAMA, PROGRAMAS, TIPOS, identificar_cuenta, siguiente_cuenta)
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
    usuarios = {}
    for user in json.loads(result.stdout):
        key = (user["clase"], user["correo"].strip().lower())
        if key in usuarios:
            raise RuntimeError(f"Duplicate account in database: {key[1]}")
        usuarios[key] = user
    return usuarios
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
        raise RuntimeError(f"HTTP {result.status}: account operation was not confirmed.")
    return result.json()
def create_admin(page, email, password):
    from playwright.sync_api import expect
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
        raise RuntimeError("Super administrator was not created")
    expect(
        page.get_by_role("main").get_by_role(
            "link", name="Nueva cuenta", exact=True
        )
    ).to_be_visible(timeout=10000)
    print(f"[CREATED] Administrator: {email}")
def login_admin(page, email, password):
    from playwright.sync_api import expect
    page.goto(f"{BASE_URL}/tramite")
    page.get_by_role(
        "heading", name="Soy personal", exact=True
    ).click()
    page.locator('input[name="correo"]').fill(email)
    page.locator('input[name="password"]').fill(password)
    session = submit_form(page, "Entrar", "/sesion")
    if session["puesto"] != "super_admin":
        raise RuntimeError("Super administrator is required")
    expect(
        page.get_by_role("main").get_by_role(
            "link", name="Nueva cuenta", exact=True
        )
    ).to_be_visible(timeout=10000)
def create_staff(page, name, email, password, role, delegation):
    from playwright.sync_api import expect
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


def cuenta_valida(user, role=None, delegation=None):
    return bool(user and user.get('activo') is True and user.get('puesto') == role
                and user.get('delegacion') == delegation)


def correos_registrados(existing):
    return {correo for _, correo in existing}


def verificar_catalogo(existing):
    print('\n--- APPLICANTS BY PROGRAM ---')
    total = 0
    for programa, cuentas in CUENTAS_POR_PROGRAMA.items():
        base = sum(cuenta_valida(existing.get(('solicitante', c.correo))) for c in cuentas)
        adicionales = sum(
            clase == 'solicitante' and cuenta_valida(user)
            and (c := identificar_cuenta(correo)) is not None
            and c.programa == programa and c.correo not in {b.correo for b in cuentas}
            for (clase, correo), user in existing.items()
        )
        total += base
        print(f'{programa}: {base}/5 base | {adicionales} active additional accounts')
    print(f'Base total: {total}/25')


def registrar_cuenta(existing, clase, correo, role, delegation, crear, resumen):
    """Recheck before creation and verify the record afterward without updating accounts."""
    existing = get_existing_users()
    correo = correo.lower()
    key = (clase, correo)
    if key in existing:
        if cuenta_valida(existing[key], role, delegation):
            print(f'[EXISTING] {correo}', flush=True)
            resumen['existentes'].append(correo)
            return
        print(f'[CONFLICT] {correo}: inactive account or incompatible institutional profile.', flush=True)
        resumen['conflictos'].append(correo)
        return
    if correo in correos_registrados(existing):
        print(f'[CONFLICT] {correo}: used by another account class.', flush=True)
        resumen['conflictos'].append(correo)
        return
    try:
        crear()
    except Exception as exc:
        # A delayed response can arrive after commit. Never retry blindly.
        print(f'[NOTICE] {correo}: creation not confirmed ({type(exc).__name__}); checking database.', flush=True)
    final = get_existing_users()
    if cuenta_valida(final.get(key), role, delegation):
        resumen['creados'].append(correo)
        print(f'[CREATED/VERIFIED] {correo}', flush=True)
    else:
        resumen['conflictos'].append(correo)
        print(f'[BLOCKED] {correo}: registration not confirmed. It will not be retried automatically.', flush=True)


def main():
    parser = argparse.ArgumentParser(description='Create and verify local fictional accounts for the five programs.')
    grupo = parser.add_mutually_exclusive_group()
    grupo.add_argument('--solo-cc', action='store_true', help='Create only the five CC applicants (compatibility).')
    grupo.add_argument('--programa', type=str.upper, choices=PROGRAMAS, help='Target program.')
    grupo.add_argument('--todos', action='store_true', help='Create or reuse the 25 base accounts.')
    grupo.add_argument('--listar', action='store_true', help='List base and additional accounts without creating anything.')
    parser.add_argument('--tipo', choices=TIPOS, help='Additional applicant profile.')
    parser.add_argument('--nuevo', action='store_true', help='Create exactly one additional account with the selected profile.')
    args = parser.parse_args()
    if args.nuevo and (not args.programa or not args.tipo):
        parser.error('--nuevo requires --programa and --tipo.')
    if args.tipo and not args.nuevo:
        parser.error('--tipo must be used with --nuevo.')
    resumen = {'creados': [], 'existentes': [], 'conflictos': []}
    try:
        existing = get_existing_users()
        if args.listar:
            verificar_catalogo(existing)
            print('\n--- REGISTERED SYNTHETIC ACCOUNTS ---')
            for (clase, correo), user in sorted(existing.items()):
                c = identificar_cuenta(correo)
                if clase == 'solicitante' and c:
                    print(f'{c.programa:3} | {c.tipo:14} | {correo} | {"active" if cuenta_valida(user) else "inactive/conflict"}')
            return
        programas = PROGRAMAS if args.todos else (args.programa or 'CC',)
        cuentas = [c for programa in programas for c in CUENTAS_POR_PROGRAMA[programa]]
        crear_personal = not (args.solo_cc or args.programa or args.todos)
        if args.nuevo:
            # Require all five valid base accounts before extending the program catalog.
            faltantes = [c.correo for c in cuentas if not cuenta_valida(existing.get(('solicitante', c.correo)))]
            if faltantes:
                print('[BLOCKED] Complete the five base accounts first: ' + ', '.join(faltantes))
                print(f'Run --programa {args.programa} without --nuevo.')
                raise SystemExit(1)
            cuentas = [siguiente_cuenta(args.programa, args.tipo, correos_registrados(existing))]
        print('\n--- USER CREATION ---')
        print(f'Programs: {", ".join(programas)} | target applicants: {len(cuentas)} | staff: {"Yes" if crear_personal else "No"}')
        if args.nuevo:
            print(f'Additional account: {cuentas[0].correo}')
        from cc_automation.comun.credenciales import CredencialesLocales
        from playwright.sync_api import sync_playwright
        password = CredencialesLocales.password()
        if len(password) < 8:
            raise ValueError('The password must contain at least 8 characters.')
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=False, slow_mo=350)
            try:
                if crear_personal:
                    admin_email = 'arranque@example.test'
                    page = browser.new_page()
                    try:
                        admin = existing.get(('personal', admin_email))
                        if admin is not None:
                            if not cuenta_valida(admin, 'super_admin', None):
                                raise RuntimeError('Bootstrap account is incompatible or inactive.')
                            login_admin(page, admin_email, password)
                        elif any(u.get('puesto') == 'super_admin' for u in existing.values()):
                            raise RuntimeError('Another super administrator exists; it will not be created or replaced.')
                        elif admin_email in correos_registrados(existing):
                            raise RuntimeError('Bootstrap email conflicts with another account.')
                        else:
                            create_admin(page, admin_email, password)
                        for name, role, delegation in PERSONAL:
                            email = f'{DELEGATION_EMAILS.get(delegation, role)}@example.test'
                            registrar_cuenta(existing, 'personal', email, role, delegation or None,
                                lambda: create_staff(page, name, email, password, role, delegation), resumen)
                    finally:
                        page.close()
                for c in cuentas:
                    if args.nuevo and c.correo in correos_registrados(get_existing_users()):
                        print(f'[BLOCKED] {c.correo}: another process used the sequence number. Check --listar before retrying.')
                        resumen['conflictos'].append(c.correo)
                        break
                    registrar_cuenta(existing, 'solicitante', c.correo, None, None,
                        lambda: create_applicant(browser, c.nombre, c.correo, password), resumen)
            finally:
                browser.close()
        final = get_existing_users()
        faltantes = [c.correo for c in cuentas if not cuenta_valida(final.get(('solicitante', c.correo)))]
        verificar_catalogo(final)
        print('\n--- SUMMARY ---')
        print(f"Created/verified: {len(resumen['creados'])} | Existing: {len(resumen['existentes'])} | Conflicts: {len(resumen['conflictos'])}")
        print(f'Target applicants verified: {len(cuentas)-len(faltantes)}/{len(cuentas)}')
        if args.nuevo and not faltantes and not resumen['conflictos']:
            print(f'[PASS] Additional account: {cuentas[0].correo} | profile: {cuentas[0].tipo}')
        if faltantes or resumen['conflictos']:
            raise SystemExit(1)
    except KeyboardInterrupt:
        print('\n[CANCELLED] Check --listar before retrying. Created accounts are preserved.')
        raise SystemExit(130) from None
    except Exception as exc:
        print(f'[BLOCKED] {type(exc).__name__}: {exc}')
        print('Check --listar before retrying. No accounts are deleted or modified.')
        raise SystemExit(1) from None


if __name__ == '__main__':
    main()
