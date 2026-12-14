"""Responde una queja ficticia existente del expediente y programa seleccionados."""
from urllib.parse import urlparse
from cc_automation.comun.area_final import AreaFinalAutomation, ConfiguracionAreaFinal, local
from cc_automation.comun.modelos import BASE
from cc_automation.comun.registro_solicitante import api_get


class OrganoControlAutomation(AreaFinalAutomation):
    def __init__(self):
        super().__init__(ConfiguracionAreaFinal('organo_control', 'organo_control', 'CC_FLUJO_CONTROL_RESULTADO'))

    def ejecutar(self, page, identificador):
        bd = self.expediente_local(identificador)
        filas = api_get(page, '/quejas')
        candidatas = [f for f in filas if f.get('solicitud_id') == identificador and self.ficticio(f, self.programa)
                      and f.get('nombre_predio') == bd['nombre_predio'] and 'prueba' in str(f.get('texto', '')).casefold()]
        pendientes = [f for f in candidatas if not f.get('respuesta')]
        respuesta = 'Respuesta ficticia de prueba de software, sin validez oficial.'
        if not pendientes:
            existentes = [f for f in candidatas if f.get('respuesta') == respuesta]
            if len(existentes) == 1:
                self.evidencia.resultado.update({'queja_id': existentes[0]['id'], 'persistencia_verificada': True})
                self.evidencia.registrar('Respuesta', 'PASS', 'Respuesta ficticia existente comprobada por API.')
                return
            raise RuntimeError('No hay queja ficticia pendiente del expediente; primero debe presentarla el solicitante.')
        if len(pendientes) != 1:
            raise RuntimeError('Hay varias quejas pendientes; no se elegirá una arbitrariamente.')
        fila = pendientes[0]
        ident = fila['id']
        self.evidencia.resultado['queja_id'] = ident
        page.goto(BASE + '/tramite/quejas')
        page.get_by_role('heading', name='Quejas', exact=True).wait_for()
        tarjeta = page.locator('section.bloque').filter(has_text=fila['texto']).filter(has_text=fila['nombre_predio'])
        tarjeta.wait_for()
        if tarjeta.count() != 1:
            raise RuntimeError('La tarjeta de la queja no es única.')
        tarjeta.locator('textarea[name=respuesta]').fill(respuesta)
        self.evidencia.captura(page, 'respuesta_preparada')
        if input('Escribe GUARDAR para registrar la respuesta ficticia; Enter cancela: ').strip() != 'GUARDAR':
            raise RuntimeError('Operación cancelada.')
        vigentes = [f for f in api_get(page, '/quejas') if f.get('id') == ident and f.get('solicitud_id') == identificador and self.ficticio(f, self.programa) and not f.get('respuesta')]
        if len(vigentes) != 1:
            raise RuntimeError('La queja cambió; no se sobrescribirá.')
        ruta = f'/api/tramite/v1/quejas/{ident}/respuesta'
        self.ruta_autorizada = ruta
        with page.expect_response(lambda r: local(r.url) and r.request.method == 'POST' and urlparse(r.url).path == ruta) as pending:
            tarjeta.get_by_role('button', name='Guardar respuesta', exact=True).click()
        if not pending.value.ok:
            raise RuntimeError(f'HTTP {pending.value.status}')
        actual = [f for f in api_get(page, '/quejas') if f.get('id') == ident and f.get('solicitud_id') == identificador and self.ficticio(f, self.programa)]
        ok = len(actual) == 1 and actual[0].get('respuesta') == respuesta
        self.evidencia.resultado['persistencia_verificada'] = ok
        self.evidencia.captura(page, 'respuesta_resultado')
        self.evidencia.registrar('Respuesta', 'PASS' if ok else 'FAIL', 'Respuesta verificada.' if ok else 'Respuesta no confirmada.')
