"""Aviso fiduciario de prueba. La implementación productiva actual solo ofrece PSA."""
from datetime import date
from urllib.parse import urlparse
from cc_automation.comun.area_final import AreaFinalAutomation, ConfiguracionAreaFinal, local
from cc_automation.comun.flujo import pdf_ficticio
from cc_automation.comun.modelos import BASE
from cc_automation.comun.registro_solicitante import api_get


class FiduciariaAutomation(AreaFinalAutomation):
    programas = ('PSA',)

    def __init__(self):
        super().__init__(ConfiguracionAreaFinal('fiduciaria', 'fiduciaria', 'CC_FLUJO_FIDUCIARIA_RESULTADO', 'PSA'))

    def ejecutar(self, page, identificador):
        bd = self.expediente_local(identificador)
        fila = api_get(page, f'/fiduciaria/entregas/{identificador}')
        if fila.get('id') != identificador or not self.ficticio(fila, self.programa) or fila.get('nombre_predio') != bd['nombre_predio']:
            raise RuntimeError('El expediente fiduciario no coincide con el seleccionado.')
        adhesion = any(a.get('clase') == 'contrato_adhesion' for a in fila.get('archivos') or [])
        if not ((fila.get('contrato') or {}).get('formalizado') or adhesion):
            raise RuntimeError('No se confirmó el contrato de adhesión en el expediente.')
        tipo = 'Aviso ficticio de prueba de software'
        def validos(actual):
            return [a for a in actual.get('entregas') or [] if a.get('tipo') == tipo and a.get('documento_id')]
        avisos = fila.get('entregas') or []
        if avisos:
            existentes = validos(fila)
            if len(existentes) != 1:
                raise RuntimeError('Ya hay avisos o hay duplicados; no se realizará otra escritura.')
            self.evidencia.resultado.update({'persistencia_verificada': True, 'aviso': existentes[0]})
            self.evidencia.registrar('Aviso', 'PASS', 'Aviso ficticio ya existente, verificado sin modificarlo.')
            return
        page.goto(f'{BASE}/tramite/fiduciaria/{identificador}')
        page.locator('input[name=fecha]').fill(date.today().isoformat())
        page.locator('input[name=tipo]').fill(tipo)
        page.locator('input[name=monto]').fill('1000.00')
        archivo = self.evidencia.carpeta / 'COMPROBANTE_FICTICIO_SIN_VALIDEZ.pdf'
        pdf_ficticio(archivo)
        page.locator('input[name=archivo]').set_input_files(str(archivo))
        self.evidencia.captura(page, 'aviso_preparado')
        if input('Escribe GUARDAR para registrar el aviso ficticio (no es un pago real): ').strip() != 'GUARDAR':
            raise RuntimeError('Operación cancelada.')
        if (api_get(page, f'/fiduciaria/entregas/{identificador}').get('entregas') or []):
            raise RuntimeError('El expediente cambió; no se duplicará el aviso.')
        ruta = f'/api/tramite/v1/fiduciaria/entregas/{identificador}'
        self.ruta_autorizada = ruta
        with page.expect_response(lambda r: local(r.url) and r.request.method == 'POST' and urlparse(r.url).path == ruta) as pending:
            page.get_by_role('button', name='Guardar aviso', exact=True).click()
        if not pending.value.ok:
            raise RuntimeError(f'HTTP {pending.value.status}')
        actual = api_get(page, f'/fiduciaria/entregas/{identificador}')
        resultados = validos(actual)
        ok = (actual.get('id') == identificador and self.ficticio(actual, self.programa) and len(resultados) == 1 and
              str(resultados[0].get('monto')) in ('1000', '1000.00') and str(resultados[0].get('fecha', ''))[:10] == date.today().isoformat())
        self.evidencia.resultado.update({'persistencia_verificada': ok, 'aviso': resultados[0] if ok else None})
        self.evidencia.captura(page, 'aviso_resultado')
        self.evidencia.registrar('Aviso', 'PASS' if ok else 'FAIL', 'Aviso confirmado.' if ok else 'No se confirmó el aviso esperado.')
