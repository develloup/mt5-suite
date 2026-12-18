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
import retain_dsl_wheelhouse as retained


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

    def test_retained_wheelhouse_roundtrip_and_tamper(self):
        lock = mf.freeze(mf.read(ROOT / 'suite.json'), 'a'*40, lambda *_: 'b'*40)
        lock['version'] = 'v1.0.0'
        lock['verification'] = {'upgrade_from': None}
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            build = lock['build']
            cell = root / f'marketforge-python-{build["linux_runner"]}-{build["tool_python"]}-base'
            cell.mkdir()
            report = cell/'environment.json'; report.write_text('{}')
            (cell/'dsl-wheelhouse-selection.json').write_text('{}')
            wheel = cell/'dist'/'own.whl'; wheel.parent.mkdir(); wheel.write_bytes(b'wheel')
            output = root/'published'; output.mkdir()
            with patch.object(retained, 'verify_wheelhouse'), patch.object(retained, 'validate_inputs', return_value=({}, {'own': ('1', wheel)}, {}, report)):
                retained.retain(lock, root, output)
                name = 'marketforge-v1.0.0-dsl-wheelhouse.zip'
                archive = output/name
                mf.write(output/'suite.lock.json', lock)
                mf.write(output/'release-assets.json', {'version':lock['version'], 'lock_digest':mf.digest(lock), 'assets':{name:{'sha256':mf.file_sha256(archive), 'size':archive.stat().st_size}}})
                retained.restore(lock['version'], output, root/'restored')
                self.assertEqual((root/'restored/dist/own.whl').read_bytes(), b'wheel')
                archive.write_bytes(b'bad')
                with self.assertRaisesRegex(ValueError, 'checksum mismatch'):
                    retained.restore(lock['version'], output, root/'bad')
