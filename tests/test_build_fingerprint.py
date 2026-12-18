import sys
from pathlib import Path
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from build_fingerprint import build_fingerprint
from artifact_store import ReleaseArtifactStore
from test_artifact_store import Fake


class FingerprintTests(unittest.TestCase):
    def test_identity(self):
        args = dict(lock={'suite_commit': 'a'*40, 'version': 'v1.1.0-rc1'},
                    cell='cpp-linux', environment={'compiler': 'gcc 15', 'image': '123'},
                    dependencies={'lock': 'sha256:'+'b'*64})
        original = build_fingerprint(**args)
        self.assertEqual(original, build_fingerprint(**dict(args, environment=dict(reversed(list(args['environment'].items()))))))
        for change in (dict(cell='cpp-windows'), dict(environment={'compiler': 'gcc 16'}),
                       dict(dependencies={'lock': 'sha256:'+'c'*64}),
                       dict(lock=dict(args['lock'], suite_commit='d'*40))):
            self.assertNotEqual(original, build_fingerprint(**dict(args, **change)))
        with self.assertRaises(ValueError):
            build_fingerprint(**dict(args, environment={}))

    def test_resume_requires_baseline(self):
        api = Fake()
        store = ReleaseArtifactStore.create('owner/repo', 'v1.1.0-rc1', 'a'*40, api)
        resume = lambda: ReleaseArtifactStore.resume_baseline('owner/repo', 42, store.version, store.commit, api)
        self.assertEqual(resume().release_id, 42)
        api.rows = [{'name': 'marketforge-suite-lock.json'}]
        self.assertEqual(resume().release_id, 42)
        api.rows.append({'name': 'cell.zip'})
        self.assertEqual(resume().release_id, 42)
        api.rows.pop(0)
        with self.assertRaises(ValueError):
            resume()
        api.rows.clear()
        api.release['draft'] = False
        with self.assertRaises(ValueError):
            resume()
