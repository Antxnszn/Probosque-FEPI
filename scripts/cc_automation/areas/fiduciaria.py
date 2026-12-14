"""Prepara y registra un aviso ficticio de Fiduciaria para PSA."""
from datetime import date
from urllib.parse import urlparse

from playwright.sync_api import Page

from cc_automation.comun.area_final import AreaFinalAutomation, ConfiguracionAreaFinal
from cc_automation.comun.flujo import pdf_ficticio
from cc_automation.comun.modelos import BASE
from cc_automation.comun.registro_solicitante import api_get


class FiduciariaAutomation(AreaFinalAutomation):
    def __init__(self) -> None:
        super().__init__(ConfiguracionAreaFinal('fiduciaria', 'fiduciaria', 'CC_FLUJO_FIDUCIARIA_RESULTADO', 'PSA'))

    def ejecutar(self, page: Page, identificador: int | None) -> None:
        filas = api_get(page, '/fiduciaria/entregas')
        page.goto(BASE + '/tramite/fiduciaria')
        page.get_by_role('heading', name='Entregas de PSAHEM').wait_for()
        self.evidencia.captura(page, 'bandeja')
        candidatos = [f for f in filas if f.get('programa') == 'PSA' and self.ficticio(f, 'PSA') and not f.get('entregas') and (identificador is None or f.get('id') == identificador)]
        if not candidatos:
            raise RuntimeError('No hay contrato PSA ficticio formalizado sin avisos disponible para Fiduciaria.')
        fila = sorted(candidatos, key=lambda f: f['id'])[0]
        ident = fila['id']
        self.evidencia.resultado.update({'programa': 'PSA', 'solicitud_id': ident})
        page.goto(BASE + f'/tramite/fiduciaria/{ident}')
        page.locator('input[name=fecha]').fill(date.today().isoformat())
        page.locator('input[name=tipo]').fill('Aviso ficticio de prueba de software')
        page.locator('input[name=monto]').fill('1000.00')
        archivo = self.evidencia.carpeta / 'comprobante_ficticio.pdf'
        pdf_ficticio(archivo)
        page.locator('input[name=archivo]').set_input_files(str(archivo))
        self.evidencia.captura(page, 'aviso_preparado')
        print('Revisa el aviso ficticio en Chromium antes de continuar.', flush=True)
        if input('Escribe GUARDAR para registrar el aviso; Enter cancela: ').strip() != 'GUARDAR':
            self.evidencia.registrar('Aviso', 'BLOCKED', 'El aviso preparado no se guardó.')
            return
        ruta = f'/api/tramite/v1/fiduciaria/entregas/{ident}'
        self.ruta_autorizada = ruta
        with page.expect_response(lambda r: r.request.method == 'POST' and urlparse(r.url).path == ruta) as pendiente:
            page.get_by_role('button', name='Guardar aviso').click()
        if not pendiente.value.ok:
            raise RuntimeError(f'El guardado del aviso devolvió HTTP {pendiente.value.status}.')
        actual = api_get(page, f'/fiduciaria/entregas/{ident}')
        avisos = actual.get('entregas') or []
        validos = [a for a in avisos if a.get('tipo') == 'Aviso ficticio de prueba de software' and a.get('fecha', '')[:10] == date.today().isoformat() and str(a.get('monto')) in ('1000.00', '1000') and a.get('documento_id')]
        self.evidencia.resultado.update({'persistencia_verificada': len(validos) == 1, 'aviso': validos[0] if len(validos) == 1 else None})
        self.evidencia.captura(page, 'aviso_resultado')
        self.evidencia.registrar('Aviso', 'PASS' if len(validos) == 1 else 'FAIL', 'Persistencia verificada por API.' if len(validos) == 1 else 'No se confirmó un aviso único con los valores esperados.')
