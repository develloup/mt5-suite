import sys
import re
from importlib.metadata import PackageNotFoundError, version
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from cell_provenance import python_environment
from build_fingerprint import build_fingerprint


class PythonResumeTests(unittest.TestCase):
    def test_environment_is_independent_of_build_outputs(self):
        with patch('cell_provenance.measured_environment', return_value={'python': '3.14'}):
            with patch('importlib.metadata.version', return_value='25.0'):
                self.assertEqual(python_environment(), {'python': '3.14',
                    'bootstrap_pip': '25.0', 'python_resume_schema': '1'})

    def test_measured_environment_satisfies_fingerprint_contract(self):
        # The local test interpreter need not provide pip; the real platform
        # and Python identities are still measured, not replaced by fixtures.
        with patch('importlib.metadata.version', return_value='25.0') as metadata:
            environment = python_environment()
        metadata.assert_called_once_with('pip')
        self.assertEqual(environment['python'], sys.version)
        self.assertTrue(build_fingerprint(lock={'suite_commit': 'a'*40},
            cell='python-linux', environment=environment, dependencies={}).startswith('sha256:'))

    def test_real_environment_respects_pip_availability(self):
        # Test the actual interpreter in both a development environment
        # without pip and a provisioned release-build interpreter.
        try:
            installed = version('pip')
        except PackageNotFoundError:
            with self.assertRaisesRegex(ValueError, 'Missing pip metadata'):
                python_environment()
        else:
            environment = python_environment()
            self.assertEqual(environment['bootstrap_pip'], installed)
            self.assertTrue(build_fingerprint(lock={'suite_commit': 'a'*40},
                cell='python-linux', environment=environment, dependencies={}).startswith('sha256:'))

    def test_missing_pip_metadata_blocks_release_provenance(self):
        with patch('importlib.metadata.version', side_effect=PackageNotFoundError('pip')):
            with self.assertRaisesRegex(ValueError, 'Missing pip metadata'):
                python_environment()

    def test_workflow_gates_build_and_upload(self):
        workflow = (ROOT / '.github/workflows/build-python.yml').read_text()
        check = workflow.index('id: reuse')
        self.assertLess(check, workflow.index('repository: ${{ needs.plan.outputs.common_py_repository }}'))
        # Check each expensive step rather than the number of repeated guards.
        # S6 adds the simulator checkout and the Common test runtime setup.
        steps = workflow[check:].split('\n      - ')[1:]
        markers = [f'needs.plan.outputs.{component}_repository' for component in
                   ('common_py', 'pipeline_py', 'research_py', 'models_py',
                    'orchestrator_py', 'simulator_cpp')]
        markers += ['name: Provide Common test locale and Qt runtime',
                    'name: Prepare own package versions',
                    'name: Import verified wheel candidates from earlier RC',
                    'name: Build and validate in NEW environments',
                    'name: Store validated Python packages in draft']
        for marker in markers:
            with self.subTest(step=marker):
                matches = [step for step in steps if marker in step]
                self.assertEqual(len(matches), 1)
                guard = re.search(r'^        if: (.+)$', matches[0], re.MULTILINE)
                self.assertIsNotNone(guard)
                self.assertIn("steps.reuse.outputs.reused != 'true'", guard.group(1))
                if marker in ('needs.plan.outputs.simulator_cpp_repository',
                              'name: Provide Common test locale and Qt runtime'):
                    self.assertIn("matrix.profile == 'base'", guard.group(1))
                if marker == 'name: Provide Common test locale and Qt runtime':
                    self.assertIn("runner.os == 'Linux'", guard.group(1))
                if marker == 'name: Store validated Python packages in draft':
                    self.assertIn('success()', guard.group(1))
        self.assertIn('python_release_bundle.py --check-reuse', workflow)
