from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import prepare_stable_draft as draft


class StableDraftTests(unittest.TestCase):
    def test_pinned_lock_transfer(self):
        lock = {'version': 'v1.2.3', 'suite_commit': 'a'*40, 'promotion': {'candidate': 'v1.2.3-rc1'}}
        store = Mock(release_id=42)
        create = Mock(return_value=store)
        with patch.object(draft.mf, 'read', return_value=lock), patch.object(draft.mf, 'validate', return_value=lock), patch.object(draft, 'put_lock', return_value='sha256:'+'b'*64) as put:
            self.assertEqual(draft.prepare('owner/repo', Path('lock.json'), create), (42, 'sha256:'+'b'*64))
            create.assert_called_once_with('owner/repo', 'v1.2.3', 'a'*40)
            put.assert_called_once_with(store, Path('lock.json'))
            lock.pop('promotion')
            with self.assertRaises(ValueError):
                draft.prepare('owner/repo', Path('lock.json'), create)
            self.assertEqual(create.call_count, 1)

    def test_workflow_routes(self):
        release = (ROOT / '.github/workflows/release-suite.yml').read_text()
        build = (ROOT / '.github/workflows/build-suite.yml').read_text()
        self.assertIn('stable_release_id: ${{ needs.prepare.outputs.release_id }}', release)
        self.assertNotIn('actions/upload-artifact', release)
        self.assertIn("&& inputs.stable_release_id == ''", build)
        self.assertIn('MF_LOCK_ASSET_DIGEST: ${{ inputs.stable_lock_digest }}', build)


    def test_stable_contract_tests_use_tooling_not_promoted_manifest(self):
        build = (ROOT / '.github/workflows/build-suite.yml').read_text()
        contracts = build.split('  suite-contracts:\n', 1)[1].split('  preflight:\n', 1)[0]
        self.assertIn(
            "source_commit: ${{ (inputs.stable_release_id != '' && github.sha) || inputs.source_commit || github.sha }}",
            contracts,
        )
        config = build.split('  config:\n', 1)[1].split('  suite-contracts:\n', 1)[0]
        self.assertIn('source_commit: ${{ inputs.source_commit || github.sha }}', config)
        draft_job = build.split('  draft:\n', 1)[1].split('  python-release:\n', 1)[0]
        self.assertIn('ref: ${{ inputs.source_commit || github.sha }}', draft_job)
        self.assertIn('MF_LOCK_ASSET_DIGEST: ${{ inputs.stable_lock_digest }}', draft_job)


    def test_stable_installer_fixtures_run_only_on_tooling_manifest(self):
        build = (ROOT / '.github/workflows/build-suite.yml').read_text()
        preflight = (ROOT / '.github/workflows/suite-preflight.yml').read_text()
        self.assertIn('run: python -I -m unittest discover -s tests -p installer_integration.py -v', preflight)
        self.assertIn('needs: [config, preflight, suite-contracts]', build)
        packages = build.split('  packages-release:\n', 1)[1].split('  verify-release:\n', 1)[0]
        self.assertIn('needs: [draft, python-release, cpp-release]', packages)
        self.assertIn(
            "if: steps.resume.outputs.reused != 'true' && runner.os == 'Windows' && inputs.stable_release_id == ''\n"
            '        run: python -I -m unittest discover -s tests -p installer_integration.py -v',
            packages,
        )
        self.assertIn('run: python -I tools/package_suite.py', packages)
        verify = build.split('  verify-release:\n', 1)[1].split('  assemble-release:\n', 1)[0]
        self.assertIn('needs: [draft, packages-release]', verify)
        self.assertIn('run: python -X utf8 -I tools/check_installation.py --execute', verify)
