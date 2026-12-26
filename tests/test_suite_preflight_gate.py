"""Both language builds must depend on one platform-wide Suite gate."""
from pathlib import Path
import unittest

WORKFLOWS = Path(__file__).resolve().parents[1] / '.github/workflows'


class SuitePreflightGateTests(unittest.TestCase):
    def test_controller_blocks_draft_and_both_builds(self):
        text = (WORKFLOWS / 'build-suite.yml').read_text()
        self.assertIn('needs: [config, preflight, suite-contracts]', text)
        self.assertIn('uses: ./.github/workflows/suite-preflight.yml', text)
        for job in ('python-release', 'cpp-release'):
            self.assertIn(f'  {job}:\n    needs: draft', text)

    def test_standalone_gate_is_not_optional_on_failure(self):
        for name in ('build-python.yml', 'build-cpp.yml'):
            with self.subTest(workflow=name):
                text = (WORKFLOWS / name).read_text()
                self.assertIn("if: inputs.release_id == ''\n    uses: ./.github/workflows/suite-preflight.yml", text)
                self.assertIn('needs: [config, suite-contracts]', text)
                self.assertIn("needs.suite-contracts.result == 'success'", text)
                self.assertIn("inputs.release_id != '' && needs.suite-contracts.result == 'skipped'", text)
                self.assertIn("needs.config.result == 'success'", text)
                self.assertNotIn('unittest discover -s tests', text)

    def test_common_gate_uses_both_manifest_runners_and_pinned_commit(self):
        text = (WORKFLOWS / 'suite-preflight.yml').read_text()
        for part in ('${{ inputs.linux_runner }}', '${{ inputs.windows_runner }}',
                     'ref: ${{ inputs.source_commit }}', 'python-version: ${{ inputs.tool_python }}',
                     'unittest discover -s tests -v', 'installer_integration.py', 'release_integration.py'):
            self.assertIn(part, text)
        self.assertNotIn('continue-on-error', text)
