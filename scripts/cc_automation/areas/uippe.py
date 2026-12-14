"""Contrasta los indicadores y los PDF de cierre del programa seleccionado."""
from cc_automation.comun.area_final import AreaFinalAutomation, ConfiguracionAreaFinal
from cc_automation.comun.modelos import BASE
from cc_automation.comun.registro_solicitante import api_get
from cc_automation.areas.gestion_documental import verificar_documentos


NOMBRES_PROGRAMAS = {
    "CC": "Capturando Carbono", "PSA": "Pago por Servicios Ambientales Hidrológicos",
    "RHF": "Restauración Hidrológico-Forestal", "PS": "Plantaciones Sustentables",
    "MFS": "Manejo Forestal Sustentable",
}


class UippeAutomation(AreaFinalAutomation):
    def __init__(self):
        super().__init__(ConfiguracionAreaFinal('uippe', 'uippe', 'CC_FLUJO_UIPPE_RESULTADO'))

    def indicadores(self, page):
        filas = [f for f in api_get(page, '/indicadores') if f.get('programa') == self.programa]
        if len(filas) != 1:
            raise RuntimeError('La API no devolvió un indicador único para el programa.')
        nombre = NOMBRES_PROGRAMAS[self.programa]
        page.goto(BASE + '/tramite/indicadores')
        page.get_by_role('heading', name='Indicadores del ejercicio', exact=True).wait_for()
        renglon = page.get_by_role('row').filter(has=page.get_by_role('cell', name=nombre, exact=True))
        renglon.wait_for(timeout=15000)
        visible = [c.strip() for c in renglon.locator('td').all_text_contents()]
        esperado = [nombre, str(filas[0]['beneficiario']), str(filas[0]['lista_espera']), str(filas[0]['fuera'])]
        self.evidencia.resultado['indicadores'] = {'api': filas[0], 'pantalla': visible}
        self.evidencia.captura(page, 'indicadores')
        ok = visible == esperado
        self.evidencia.registrar(f'Indicadores {self.programa}', 'PASS' if ok else 'FAIL', f'Esperado {esperado}; observado {visible}.')
        return ok

    def ejecutar(self, page, identificador):
        ok = self.indicadores(page)
        try:
            documentos = verificar_documentos(self, page, identificador)
        except RuntimeError as exc:
            documentos = False
            self.evidencia.registrar('Expedientes de cierre', 'BLOCKED', str(exc))
        self.evidencia.resultado['persistencia_verificada'] = ok and documentos
        input('Presiona Enter cuando termines la revisión UIPPE: ')
