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
        self.assertIn("if: inputs.artifact_backend != 'github-release'\n    needs: [prepare, build]", release)
        self.assertIn("&& inputs.stable_release_id == ''", build)
        self.assertIn('MF_LOCK_ASSET_DIGEST: ${{ inputs.stable_lock_digest }}', build)
