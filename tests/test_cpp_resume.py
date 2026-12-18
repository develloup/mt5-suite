import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from cell_provenance import native_environment


class NativeResumeTests(unittest.TestCase):
    def test_native_tool_change_changes_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            tool = Path(tmp) / 'tool'
            tool.write_bytes(b'first')
            with patch('platform.system', return_value='Linux'), \
                 patch('shutil.which', return_value=str(tool)), \
                 patch('subprocess.check_output', return_value='15.2\n'):
                before = native_environment()
                tool.write_bytes(b'second')
                self.assertNotEqual(before, native_environment())
            with patch('shutil.which', return_value=None):
                with self.assertRaises(ValueError):
                    native_environment()

    def test_workflow_checks_before_checkout_and_build(self):
        workflow = (ROOT / '.github/workflows/build-cpp.yml').read_text()
        check = workflow.index('id: reuse')
        self.assertLess(workflow.index('name: Build tools'), check)
        self.assertLess(check, workflow.index('id: sources'))
        self.assertIn("if: steps.reuse.outputs.reused != 'true'\n        env:\n          VCPKG_BINARY_SOURCES", workflow)
        self.assertIn("if: steps.reuse.outputs.reused != 'true' && success() && inputs.release_id != ''", workflow)
