"""Alta secuencial de cuentas de lotes AUTO. No modifica el flujo existente.

Instalar en scripts/usuarios_auto.py. Solo registra solicitantes ficticios por UI.
No crea expedientes ni ejecuta otras etapas del trámite.
"""
from __future__ import annotations

import argparse
import fcntl
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urlparse

PROGRAMAS = ('CC', 'PSA', 'RHF', 'PS', 'MFS')
PERFILES = ('propietario', 'poseedor', 'otro', 'sociedad', 'nucleo_agrario')
ROOT = Path(__file__).resolve().parent
LOTES = ROOT / 'evidencias' / 'automatico' / 'lotes'
PATRON = re.compile(r'auto\.(cc|psa|rhf|ps|mfs)\.(propietario|poseedor|otro|sociedad|nucleoagrario)\.(\d{4})@example\.test', re.I)


def casos(programas, lote):
    return [dict(programa=p, tipo=t, escenario=f'AUTO-{p}-{lote}-{i:02d}',
                 nombre_predio=f'PREDIO FICTICIO AUTO-{p}-{lote}-{i:02d}',
                 correo=f'auto.{p.lower()}.{t.replace("_", "")}.{lote}@example.test')
            for p in programas for i, t in enumerate(PERFILES, 1)]


def siguiente_lote(usuarios, carpeta):
    numeros = [int(m[3]) for _, correo in usuarios if (m := PATRON.fullmatch(correo))]
    numeros.extend(int(p.name[5:]) for p in carpeta.iterdir()
                   if p.is_dir() and re.fullmatch(r'AUTO-\d{4}', p.name))
    n = max(numeros, default=0) + 1
    if n > 9999:
        raise RuntimeError('Se agotó el espacio de identificadores de cuatro dígitos.')
    return f'{n:04d}'


def guardar(path, manifest):
    tmp = path.with_suffix('.tmp')
    tmp.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    tmp.replace(path)


def verificar_manifest(manifest, lote):
    ps = manifest.get('programas')
    if (manifest.get('lote') != lote or not isinstance(ps, list) or not ps or
            ps != [p for p in PROGRAMAS if p in ps]):
        raise RuntimeError('Manifiesto de lote inválido.')
    esperado = casos(ps, lote)
    actuales = manifest.get('casos') or []
    if len(actuales) != len(esperado) or any(any(a.get(k) != v for k, v in e.items()) for a, e in zip(actuales, esperado)):
        raise RuntimeError('El manifiesto contiene escenarios o correos incompatibles.')


class BrowserLocal:
    """Adaptador mínimo para create_applicant; rechaza escrituras fuera del alta."""
    def __init__(self, browser, base):
        self.browser = browser
        self.base = urlparse(base)

    def new_page(self):
        page = self.browser.new_page(service_workers='block')
        page.set_default_timeout(15000)
        def ruta(route):
            req = route.request
            dst = urlparse(req.url)
            if (dst.scheme, dst.netloc) != (self.base.scheme, self.base.netloc):
                return route.abort()
            if req.method in ('GET', 'HEAD', 'OPTIONS') or (req.method == 'POST' and dst.path == '/api/tramite/v1/cuentas/solicitante'):
                return route.continue_()
            return route.abort()
        page.route('**/*', ruta)
        return page


def procesar(manifest, path, usuarios, crear=None):
    """Reconsulta antes y después de cada alta; nunca reintenta una respuesta ambigua."""
    for caso in manifest['casos']:
        correo = caso['correo']
        actual = usuarios.get_existing_users()
        clave = ('solicitante', correo)
        otros = [k for k in actual if k[1].lower() == correo and k != clave]
        if otros or (clave in actual and not usuarios.cuenta_valida(actual[clave])):
            estado, detalle = 'BLOCKED', 'Correo en conflicto o cuenta inactiva.'
        elif clave in actual:
            estado, detalle = 'REUSED', 'Cuenta activa verificada en catálogo.'
        elif crear is None:
            estado, detalle = 'NOT_TESTED', 'Cuenta no creada; solo lectura.'
        else:
            caso.update(estado='EN_CURSO', detalle='Alta pendiente de verificación.')
            guardar(path, manifest)
            error = None
            try:
                crear(caso)
            except Exception as exc:
                error = type(exc).__name__
            final = usuarios.get_existing_users()
            if usuarios.cuenta_valida(final.get(clave)):
                estado, detalle = 'PASS', 'Alta confirmada en catálogo de cuentas.'
            else:
                estado, detalle = 'BLOCKED', f'Alta no confirmada ({error or "respuesta no persistida"}); sin reintento automático.'
        caso.update(estado=estado, detalle=detalle)
        guardar(path, manifest)
        print(f'[{estado}] {caso["escenario"]} | {correo} | {detalle}', flush=True)
    return int(any(c.get('estado') not in ('PASS', 'REUSED') for c in manifest['casos']))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modos = parser.add_mutually_exclusive_group(required=True)
    modos.add_argument('--nuevo-lote', action='store_true')
    modos.add_argument('--lote', help='Reanudar un lote AUTO de cuatro dígitos.')
    parser.add_argument('--programa', type=str.upper, choices=PROGRAMAS)
    parser.add_argument('--solo-validacion', action='store_true')
    a = parser.parse_args()
    if a.lote and (not re.fullmatch(r'\d{4}', a.lote) or a.lote == '0000'):
        parser.error('--lote requiere cuatro dígitos entre 0001 y 9999.')
    if a.lote and a.programa:
        parser.error('Al reanudar se conserva la selección original de programas.')
    if a.nuevo_lote and a.solo_validacion:
        parser.error('--solo-validacion requiere --lote existente.')
    from cc_automation.areas import usuarios
    from cc_automation.comun.credenciales import CredencialesLocales
    base = urlparse(usuarios.BASE_URL)
    if base.scheme != 'http' or base.hostname not in ('localhost', '127.0.0.1', '::1') or base.username or base.password:
        raise RuntimeError('Solo se permite la instancia local de pruebas.')
    LOTES.mkdir(parents=True, exist_ok=True)
    with (LOTES / '.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('Ya hay una ejecución de lotes en curso.') from None
        if a.nuevo_lote:
            lote = siguiente_lote(usuarios.get_existing_users(), LOTES)
            ps = [a.programa] if a.programa else list(PROGRAMAS)
            manifest = {'lote': lote, 'programas': ps, 'creado': datetime.now().isoformat(), 'casos': casos(ps, lote)}
        else:
            lote = a.lote
            path = LOTES / f'AUTO-{lote}' / 'lote.json'
            if not path.is_file():
                raise SystemExit(f'No existe el manifiesto AUTO-{lote}.')
            manifest = json.loads(path.read_text(encoding='utf-8'))
            verificar_manifest(manifest, lote)
        path = LOTES / f'AUTO-{lote}' / 'lote.json'
        print(f'AUTO-{lote} | {len(manifest["casos"])} cuentas | ejecución secuencial')
        if not a.solo_validacion:
            if input('¿Autorizas el alta de cuentas ficticias locales? [s/N]: ').strip().lower() != 's':
                return 0
        if a.nuevo_lote:
            path.parent.mkdir(exist_ok=False)
            guardar(path, manifest)
        if a.solo_validacion:
            # No modificar el manifiesto histórico cuando solo se verifica.
            for caso in manifest['casos']:
                ok = usuarios.cuenta_valida(usuarios.get_existing_users().get(('solicitante', caso['correo'])))
                print(f'[{"REUSED" if ok else "BLOCKED"}] {caso["correo"]}')
            final = usuarios.get_existing_users()
            return int(any(not usuarios.cuenta_valida(final.get(('solicitante', c['correo']))) for c in manifest['casos']))
        password = CredencialesLocales.password()
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            try:
                seguro = BrowserLocal(browser, usuarios.BASE_URL)
                result = procesar(manifest, path, usuarios, lambda c: usuarios.create_applicant(seguro, f'{c["escenario"]} {c["tipo"]}', c['correo'], password))
            finally:
                browser.close()
        print(f'Evidencia: {path}')
        return result


if __name__ == '__main__':
    raise SystemExit(main())
