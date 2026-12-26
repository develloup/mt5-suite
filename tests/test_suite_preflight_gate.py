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
                gate = text.split('  suite-contracts:\n', 1)[1].split('  plan:\n', 1)[0]
                plan = text.split('  plan:\n', 1)[1].split('    outputs:', 1)[0]
                self.assertNotIn('    if:', gate)
                self.assertIn("run_tests: ${{ inputs.release_id == '' }}", gate)
                self.assertIn('needs: [config, suite-contracts]', plan)
                self.assertNotIn('    if:', plan)
                self.assertNotIn('unittest discover -s tests', text)
                language = name.removeprefix('build-').removesuffix('.yml')
                build = text.split(f'  {language}:\n', 1)[1].split('    steps:', 1)[0]
                self.assertIn('needs: plan', build)
                self.assertNotIn('    if:', build)
                completion = text.split('  build-complete:\n', 1)[1]
                self.assertIn(f'needs: [plan, {language}]', completion)
                self.assertIn('if: ${{ !cancelled() }}', completion)
                self.assertIn('"$PLAN_RESULT" != success', completion)
                self.assertIn('"$BUILD_RESULT" != success', completion)
                self.assertIn('exit 1', completion)

    def test_preflight_bypass_is_step_level_only(self):
        text = (WORKFLOWS / 'suite-preflight.yml').read_text()
        self.assertIn('run_tests:\n        type: boolean\n        default: true', text)
        job, steps = text.split('    steps:\n', 1)
        self.assertNotIn('    if:', job)
        self.assertIn('if: ${{ !inputs.run_tests }}', steps)
        self.assertEqual(steps.count('if: inputs.run_tests\n'), 4)
        self.assertIn("if: inputs.run_tests && runner.os == 'Linux'", steps)

    def test_common_gate_uses_both_manifest_runners_and_pinned_commit(self):
        text = (WORKFLOWS / 'suite-preflight.yml').read_text()
        for part in ('${{ inputs.linux_runner }}', '${{ inputs.windows_runner }}',
                     'ref: ${{ inputs.source_commit }}', 'python-version: ${{ inputs.tool_python }}',
                     'unittest discover -s tests -v', 'installer_integration.py', 'release_integration.py'):
            self.assertIn(part, text)
        self.assertNotIn('continue-on-error', text)
