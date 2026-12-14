"""Respond to a pending fictional complaint for the selected program."""
from urllib.parse import urlparse

from playwright.sync_api import Page

from cc_automation.comun.area_final import AreaFinalAutomation, ConfiguracionAreaFinal
from cc_automation.comun.modelos import BASE
from cc_automation.comun.registro_solicitante import api_get


class OrganoControlAutomation(AreaFinalAutomation):
    def __init__(self) -> None:
        super().__init__(ConfiguracionAreaFinal('organo_control', 'organo_control', 'CC_FLUJO_CONTROL_RESULTADO', 'CC'))

    def ejecutar(self, page: Page, identificador: int | None) -> None:
        filas = api_get(page, '/quejas')
        page.goto(BASE + '/tramite/quejas')
        page.get_by_role('heading', name='Quejas', exact=True).wait_for()
        self.evidencia.captura(page, 'bandeja')
        candidatos = [f for f in filas if self.ficticio(f, f.get('programa') or '') and not f.get('respuesta') and 'prueba' in str(f.get('texto', '')).casefold() and (identificador is None or f.get('solicitud_id') == identificador)]
        if not candidatos:
            raise RuntimeError('No hay queja de prueba pendiente asociada a un predio ficticio identificable.')
        fila = sorted(candidatos, key=lambda f: f['id'])[0]
        ident = fila['id']
        self.evidencia.resultado.update({'programa': fila.get('programa'), 'solicitud_id': fila.get('solicitud_id'), 'queja_id': ident})
        tarjeta = page.locator('section.bloque').filter(has_text=fila['texto']).filter(has_text=fila['nombre_predio'])
        if tarjeta.count() != 1:
            raise RuntimeError('No se encontró una tarjeta única para la queja ficticia.')
        respuesta = 'Respuesta ficticia de prueba de software, sin validez oficial.'
        tarjeta.locator('textarea[name=respuesta]').fill(respuesta)
        self.evidencia.captura(page, 'respuesta_preparada')
        print('Revisa la respuesta ficticia en Chromium antes de continuar.', flush=True)
        if input('Escribe GUARDAR para registrar la respuesta; Enter cancela: ').strip() != 'GUARDAR':
            self.evidencia.registrar('Respuesta', 'BLOCKED', 'La respuesta preparada no se guardó.')
            return
        ruta = f'/api/tramite/v1/quejas/{ident}/respuesta'
        self.ruta_autorizada = ruta
        with page.expect_response(lambda r: r.request.method == 'POST' and urlparse(r.url).path == ruta) as pendiente:
            tarjeta.get_by_role('button', name='Guardar respuesta').click()
        if not pendiente.value.ok:
            raise RuntimeError(f'El guardado de la respuesta devolvió HTTP {pendiente.value.status}.')
        actual = [f for f in api_get(page, '/quejas') if f.get('id') == ident]
        verificada = len(actual) == 1 and actual[0].get('respuesta') == respuesta
        self.evidencia.resultado.update({'persistencia_verificada': verificada})
        self.evidencia.captura(page, 'respuesta_resultado')
        self.evidencia.registrar('Respuesta', 'PASS' if verificada else 'FAIL', 'Respuesta verificada por API.' if verificada else 'La respuesta no coincide con la API.')
