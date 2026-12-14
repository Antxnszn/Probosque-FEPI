"""Tests for safe multiprogram execution without service writes."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cc_automation.automatico.ejecutor import AutomaticRunner, STAGES, Stage, select_programs


class SelectionTests(unittest.TestCase):
    def test_exclude_cc_and_choose_single(self):
        self.assertEqual(select_programs(None, ['CC']), ['PSA', 'RHF', 'PS', 'MFS'])
        self.assertEqual(select_programs('PSA', []), ['PSA'])
        with self.assertRaises(ValueError):
            select_programs('CC', ['CC'])
        with self.assertRaises(ValueError):
            select_programs(None, ['BAD'])

    def test_positive_timeout(self):
        with self.assertRaises(ValueError):
            AutomaticRunner(['PSA'], True, 0)


class RunnerTests(unittest.TestCase):
    def test_timeout_is_blocked(self):
        runner = AutomaticRunner(['PSA'], True, 0.05)
        state, detail = runner.command([sys.executable, '-c', 'import time; time.sleep(2)'])
        self.assertEqual(state, 'BLOCKED')
        self.assertIn('máximo', detail)

    def test_missing_or_ambiguous_scenario_blocks_dependent_stage(self):
        runner = AutomaticRunner(['PSA'], True)
        stage = Stage('Área Técnica', 'areas.area_tecnica')
        self.assertFalse(runner.precondition(stage, 'PSA', None)[0])
        self.assertFalse(runner.precondition(stage, 'PSA', {'count': 2, 'duplicates': 0})[0])
        self.assertFalse(runner.precondition(stage, 'PSA', {'count': 1, 'duplicates': 1})[0])
        scenario = {'count': 1, 'duplicates': 0, 'records': [{'estado': 'recibida'}]}
        self.assertFalse(runner.precondition(stage, 'PSA', scenario)[0])

    @patch('cc_automation.automatico.ejecutor.local_service', return_value=(True, 'HTTP 200'))
    def test_validation_generates_report_without_functional_worker(self, service):
        with tempfile.TemporaryDirectory() as tmp:
            runner = AutomaticRunner(['PSA', 'RHF'], True, root=Path(tmp))
            with patch.object(runner, 'dependencies', return_value=(True, 'ok')), \
                 patch.object(runner, 'account_counts', return_value={'PSA': 5, 'RHF': 5}), \
                 patch.object(runner, 'inspect_module', return_value=('PASS', 'help')), \
                 patch.object(runner, 'run_indicator', side_effect=AssertionError('must not run')):
                self.assertEqual(runner.run(), 1)
            data = json.loads((runner.folder / 'resultado.json').read_text())
            self.assertEqual(data['programas'], ['PSA', 'RHF'])
            self.assertEqual(len(data['resultados']), len(STAGES) * 2)
            self.assertNotIn('CC', data['programas'])
            self.assertTrue((runner.folder / 'resultados.csv').is_file())
            self.assertTrue((runner.folder / 'resumen.md').is_file())
            self.assertEqual(data['matriz']['UIPPE: indicadores']['PSA'], 'NOT_TESTED')
            self.assertEqual(data['matriz']['Fiduciaria']['RHF'], 'NOT_TESTED')
            self.assertNotIn('password', json.dumps(data).lower())

    @patch('cc_automation.automatico.ejecutor.local_service', return_value=(False, 'offline'))
    def test_offline_service_blocks_and_continues(self, service):
        with tempfile.TemporaryDirectory() as tmp:
            runner = AutomaticRunner(['PSA', 'PS'], False, root=Path(tmp))
            with patch.object(runner, 'dependencies', return_value=(True, 'ok')), \
                 patch.object(runner, 'run_indicator', side_effect=AssertionError('must not run')):
                self.assertEqual(runner.run(authorized=True), 1)
            self.assertEqual(len(runner.results), len(STAGES) * 2)
            self.assertEqual(next(r.estado for r in runner.results if r.programa == 'PSA' and r.etapa == 'Solicitante'), 'BLOCKED')
            self.assertFalse(any(r.estado == 'PASS' for r in runner.results))

    @patch('cc_automation.automatico.ejecutor.local_service', return_value=(True, 'HTTP 200'))
    def test_denied_authorization_skips_functional_worker(self, service):
        with tempfile.TemporaryDirectory() as tmp:
            runner = AutomaticRunner(['PSA'], False, root=Path(tmp))
            with patch.object(runner, 'dependencies', return_value=(True, 'ok')), \
                 patch.object(runner, 'account_counts', return_value={'PSA': 5}), \
                 patch.object(runner, 'inspect_module', return_value=('PASS', 'help')), \
                 patch.object(runner, 'run_indicator', side_effect=AssertionError('must not run')):
                runner.run(authorized=False)
            self.assertEqual(next(r.estado for r in runner.results if r.etapa == 'UIPPE: indicadores'), 'NOT_TESTED')


if __name__ == '__main__':
    unittest.main()
