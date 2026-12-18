import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import marketforge as mf
from release_lock import ASSET, get_lock, put_lock


class ReleaseLockTests(unittest.TestCase):
    def test_transfer_and_identity(self):
        commit = 'a' * 40
        lock = mf.freeze(mf.read(ROOT / 'suite.json'), commit, lambda *_: 'b' * 40)
        store = Mock(version=lock['version'], commit=commit)
        digest = 'sha256:' + 'c' * 64
        store.put.return_value = {'digest': digest}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'lock.json'
            path.write_text(json.dumps(lock))
            self.assertEqual(put_lock(store, path), digest)
            store.put.assert_called_once_with(ASSET, path)
            store.get.side_effect = lambda name, target, checksum: target.write_text(json.dumps(lock))
            get_lock(store, path, digest)
            self.assertEqual(mf.read(path), lock)
            self.assertEqual(store.get.call_args.args[2], digest)
            store.commit = 'd' * 40
            with self.assertRaises(ValueError):
                get_lock(store, path, digest)
            self.assertEqual(mf.read(path), lock)
            with self.assertRaises(ValueError):
                put_lock(store, path)
            self.assertEqual(store.put.call_count, 1)

    def test_workflow_keeps_compilation_gated(self):
        workflow = (ROOT / '.github/workflows/build-suite.yml').read_text()
        self.assertIn('run: python -I tools/release_lock.py put', workflow)
        self.assertIn('lock_asset_digest: ${{ steps.store_lock.outputs.lock_asset_digest }}', workflow)
        self.assertIn("if: inputs.artifact_backend != 'github-release'", workflow)
