import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import marketforge as mf
import standalone_lock


class ReleaseOnlyTransport(unittest.TestCase):
    def test_no_actions_artifact_transport_in_active_workflows(self):
        for path in (ROOT / '.github').rglob('*.yml'):
            with self.subTest(path=path):
                for forbidden in ('actions/upload-artifact', 'actions/download-artifact',
                                  'gh run download', 'tools/artifact_storage.py', 'tools/rc_approval.py'):
                    self.assertNotIn(forbidden, path.read_text())

    def test_standalone_lock_digest(self):
        lock = mf.freeze(mf.read(ROOT / 'suite.json'), 'a'*40, lambda *_: 'b'*40)
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'lock.json'
            standalone_lock.restore(json.dumps(lock), mf.digest(lock), path)
            self.assertEqual(mf.read(path), lock)
            with self.assertRaisesRegex(ValueError, 'digest mismatch'):
                standalone_lock.restore(json.dumps(lock), '0'*64, path)
