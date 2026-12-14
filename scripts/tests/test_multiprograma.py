"""Read-only regression checks for multiprogram automation."""
import unittest
from unittest.mock import MagicMock, patch

from cc_automation.areas.gestion_documental import GestionDocumentalAutomation
from cc_automation.areas.uippe import UippeAutomation
from cc_automation.comun.cuentas_programa import (
    CUENTAS_POR_PROGRAMA, NOMBRES_PROGRAMAS, PROGRAMAS, TIPOS,
    identificar_cuenta, siguiente_cuenta,
)
from cc_automation.orquestador import ETAPAS, FlujoIntegral


class AccountCatalogTests(unittest.TestCase):
    def test_base_accounts_are_distinct_and_recognized(self):
        cuentas = [cuenta for grupo in CUENTAS_POR_PROGRAMA.values() for cuenta in grupo]
        self.assertEqual(len(cuentas), 25)
        self.assertEqual(len({cuenta.correo for cuenta in cuentas}), 25)
        for cuenta in cuentas:
            self.assertEqual(identificar_cuenta(cuenta.correo), cuenta)
        for programa in PROGRAMAS:
            self.assertEqual({cuenta.tipo for cuenta in CUENTAS_POR_PROGRAMA[programa]}, set(TIPOS))

    def test_additional_account_skips_existing_numbers(self):
        correos = {'cc.propietario.001@example.test', 'cc.propietario.003@example.test'}
        self.assertEqual(siguiente_cuenta('CC', 'propietario', correos).correo, 'cc.propietario.004@example.test')


class DocumentSelectionTests(unittest.TestCase):
    @patch('cc_automation.areas.gestion_documental.api_get')
    def test_selection_requires_program_and_fictional_property(self, api):
        api.return_value = [
            {'id': 1, 'programa': 'CC', 'nombre_predio': 'Predio ficticio'},
            {'id': 2, 'programa': 'PSA', 'nombre_predio': 'Predio real'},
            {'id': 3, 'programa': 'PSA', 'nombre_predio': 'PSA-TEST predio'},
        ]
        area = GestionDocumentalAutomation('PSA')
        self.assertEqual(area.seleccionar(MagicMock(), 3)['id'], 3)
        with self.assertRaises(RuntimeError):
            area.seleccionar(MagicMock(), 1)
        with self.assertRaises(RuntimeError):
            area.seleccionar(MagicMock(), 2)

    def test_invalid_program_is_rejected(self):
        with self.assertRaises(ValueError):
            GestionDocumentalAutomation('UNKNOWN')


class IndicatorTests(unittest.TestCase):
    @patch('cc_automation.areas.uippe.api_get')
    def test_program_specific_indicator_and_screen(self, api):
        for programa in PROGRAMAS:
            with self.subTest(programa=programa):
                api.return_value = [{'programa': programa, 'beneficiario': 1, 'lista_espera': 2, 'fuera': 3}]
                page = MagicMock()
                row = page.get_by_role.return_value.filter.return_value
                row.locator.return_value.all_text_contents.return_value = [NOMBRES_PROGRAMAS[programa], '1', '2', '3']
                area = UippeAutomation(programa)
                area.evidencia.captura = MagicMock()
                area.indicadores(page)
                self.assertEqual(area.evidencia.resultado['resultados'][-1]['estado'], 'PASS')
                self.assertEqual(area.evidencia.resultado['programa'], programa)

    @patch('cc_automation.areas.uippe.api_get', return_value=[])
    def test_missing_program_is_not_reported_as_pass(self, api):
        with self.assertRaises(RuntimeError):
            UippeAutomation('PSA').indicadores(MagicMock())


class OrchestratorTests(unittest.TestCase):
    def test_repeated_scenario_detection(self):
        fila = {'programa': 'CC', 'convocatoria_id': 1, 'nombre_predio': 'PREDIO FICTICIO CC TEST'}
        runner = FlujoIntegral()
        self.assertEqual(len(runner.duplicados(fila, [fila, dict(fila)])), 2)

    def test_duplicate_scenario_is_not_selected(self):
        runner = FlujoIntegral()
        fila = {'id': 1, 'programa': 'CC', 'convocatoria_id': 1,
                'nombre_predio': 'PREDIO FICTICIO CC-TEST-01'}
        with self.assertRaises(RuntimeError):
            runner.seleccionar_fila(fila, [fila, {**fila, 'id': 2}])
        self.assertNotIn('solicitud_id', runner.contexto)

    def test_existing_technical_assessment_is_reused(self):
        runner = FlujoIntegral()
        etapa = next(item for item in ETAPAS if item.resultado == 'TECNICA')
        detalle = runner.precondicion(etapa, {'estado': 'dictaminada_tecnico', 'dictamen_tecnico': 'factible'})
        self.assertIn('No se repetirá', detalle)


if __name__ == '__main__':
    unittest.main()
