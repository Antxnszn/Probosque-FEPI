"""Headless, read-only UIPPE indicator check for a local instance."""
import argparse
import json
import sys
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright
from cc_automation.comun.credenciales import CredencialesLocales
from cc_automation.comun.cuentas_programa import NOMBRES_PROGRAMAS, PROGRAMAS
from cc_automation.comun.modelos import BASE


def run(programa: str, carpeta: Path) -> dict:
    base = urlparse(BASE)
    if base.scheme != 'http' or base.hostname not in ('localhost', '127.0.0.1', '::1'):
        return {'estado': 'BLOCKED', 'detalle': 'La URL no corresponde a la instancia local.'}
    try:
        password = CredencialesLocales.password()
    except Exception:
        return {'estado': 'BLOCKED', 'detalle': 'No hay credenciales locales configuradas.'}
    carpeta.mkdir(parents=True, exist_ok=True)
    errores = []
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(headless=True)
        page = browser.new_page(viewport={'width': 1440, 'height': 1000})
        page.set_default_timeout(10000)
        def route_handler(route):
            req = route.request
            destino = urlparse(req.url)
            if (destino.scheme, destino.netloc) != (base.scheme, base.netloc):
                return route.abort()
            if req.method not in ('GET', 'HEAD', 'OPTIONS') and not (req.method == 'POST' and destino.path == '/api/tramite/v1/sesion'):
                return route.abort()
            return route.continue_()
        page.route('**/*', route_handler)
        page.on('response', lambda response: errores.append({'status': response.status, 'path': urlparse(response.url).path}) if response.status >= 400 else None)
        try:
            page.goto(BASE + '/tramite')
            page.get_by_role('heading', name='Soy personal', exact=True).click()
            page.locator('input[name=correo]').fill('uippe@example.test')
            page.locator('input[name=password]').fill(password)
            with page.expect_response(lambda response: response.request.method == 'POST' and urlparse(response.url).path == '/api/tramite/v1/sesion') as pending:
                page.get_by_role('button', name='Entrar', exact=True).click()
            response = pending.value
            if not response.ok or response.json().get('puesto') != 'uippe':
                return {'estado': 'BLOCKED', 'detalle': f'Inicio de sesión UIPPE no confirmado (HTTP {response.status}).', 'http': errores}
            page.wait_for_function("Boolean(localStorage.getItem('fepi_tramite_token'))")
            filas = page.evaluate('''async () => {
                const token = localStorage.getItem('fepi_tramite_token');
                const r = await fetch('/api/tramite/v1/indicadores', {headers: {Authorization: 'Bearer ' + token}});
                if (!r.ok) throw new Error('HTTP ' + r.status);
                return r.json();
            }''')
            candidatos = [f for f in filas if f.get('programa') == programa]
            if len(candidatos) != 1:
                return {'estado': 'BLOCKED', 'detalle': 'La API no devolvió un indicador único.', 'http': errores}
            page.goto(BASE + '/tramite/indicadores')
            nombre = NOMBRES_PROGRAMAS[programa]
            renglon = page.get_by_role('row').filter(has_text=nombre)
            renglon.wait_for()
            visible = [x.strip() for x in renglon.locator('td').all_text_contents()]
            fila = candidatos[0]
            esperado = [nombre, str(fila['beneficiario']), str(fila['lista_espera']), str(fila['fuera'])]
            evidencia = carpeta / 'indicadores.png'
            page.screenshot(path=str(evidencia), full_page=True)
            if visible != esperado:
                return {'estado': 'FAIL', 'detalle': f'La tabla no coincide con la API: esperado {esperado}; observado {visible}.', 'http': errores, 'evidencia': str(evidencia)}
            return {'estado': 'PASS', 'detalle': 'Indicadores visibles coinciden con la API; expedientes de cierre no verificados.', 'http': errores, 'evidencia': str(evidencia)}
        except Exception as exc:
            evidencia = carpeta / 'error.png'
            try:
                page.screenshot(path=str(evidencia), full_page=True)
            except Exception:
                evidencia = None
            return {'estado': 'BLOCKED', 'detalle': f'No se completó la consulta ({type(exc).__name__}).', 'http': errores, 'evidencia': str(evidencia) if evidencia else ''}
        finally:
            browser.close()


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument('--programa', required=True, choices=PROGRAMAS)
    parser.add_argument('--evidencia', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(run(args.programa, args.evidencia), ensure_ascii=False))


if __name__ == '__main__':
    main()
