import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from artifact_store import diagnostic_asset
from release_diagnostics import upload, remove_diagnostics, capture
from finalize_rc import snapshot


class ReleaseDiagnosticsTests(unittest.TestCase):
    def test_upload_only_reports(self):
        store = Mock()
        def put(name, archive):
            self.assertEqual(name, 'diagnostics-cpp-windows-2022-123-2.zip')
            with zipfile.ZipFile(archive) as z:
                self.assertEqual(set(z.namelist()), {'0/', '0/commands.log', '0/common-tests.xml'})
            return name
        store.put.side_effect = put
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('commands.log', 'common-tests.xml', 'package.dll'):
                (root / name).write_text('test')
            (root / 'payload').mkdir()
            (root / 'payload/private.log').write_text('not a report')
            upload(store, 'cpp-windows-2022', '123', '2', [root])
        store.check_release.assert_called_with(write=True)

    def test_namespace_and_cleanup(self):
        name = 'diagnostics-python-windows-2022-3.12-base-123-1.zip'
        self.assertTrue(diagnostic_asset(name))
        self.assertFalse(diagnostic_asset('diagnostics-unknown-123-1.zip'))
        store = Mock(repository='owner/repo')
        store.assets.return_value = {name: {'id': 42}, 'other.zip': {'id': 43}}
        remove_diagnostics(store)
        store.api.request.assert_called_once_with('repos/owner/repo/releases/assets/42', 'DELETE')
        with self.assertRaises(ValueError):
            snapshot(store, ['other.zip'])
        with self.assertRaises(ValueError):
            snapshot(store, [], draft_diagnostics=True)
        store.assets.return_value = {name: {'id': 42}}
        self.assertEqual(snapshot(store, [], draft_diagnostics=True), {})

    def test_capture_preserves_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            log = Path(tmp) / 'command.log'
            self.assertEqual(capture(log, [sys.executable, '-c', 'print("failure"); raise SystemExit(7)']), 7)
            self.assertIn(b'failure', log.read_bytes())
