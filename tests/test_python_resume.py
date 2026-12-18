import sys
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from cell_provenance import python_environment


class PythonResumeTests(unittest.TestCase):
    def test_environment_is_independent_of_build_outputs(self):
        with patch('cell_provenance.measured_environment', return_value={'python': '3.14'}):
            with patch('importlib.metadata.version', return_value='25.0'):
                self.assertEqual(python_environment(), {'python': '3.14',
                    'bootstrap_pip': '25.0', 'python_resume_schema': 1})

    def test_workflow_gates_build_and_upload(self):
        workflow = (ROOT / '.github/workflows/build-python.yml').read_text()
        check = workflow.index('id: reuse')
        self.assertLess(check, workflow.index('repository: ${{ needs.plan.outputs.common_py_repository }}'))
        self.assertEqual(workflow.count("steps.reuse.outputs.reused != 'true'"), 8)
        self.assertIn('python_release_bundle.py --check-reuse', workflow)
