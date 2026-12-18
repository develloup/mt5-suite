import importlib.util
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('artifact_store', Path(__file__).resolve().parents[1] / 'tools/artifact_store.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class Fake:
    def __init__(self):
        self.release = None
        self.rows = []
        self.payload = b''
        self.uploads = 0

    def request(self, endpoint, method='GET', data=None):
        if method == 'POST':
            self.release = dict(data, id=42)
            return self.release
        if '/releases?' in endpoint:
            return [self.release] if self.release else []
        if '/assets?' in endpoint:
            return self.rows
        return self.release

    def upload(self, repository, release_id, name, source):
        self.uploads += 1
        self.payload = source.read_bytes()
        row = dict(name=name, id=17, state='uploaded', size=len(self.payload), digest=m.fingerprint(source))
        self.rows.append(row)
        return row

    def download(self, repository, asset_id, destination):
        destination.write_bytes(self.payload)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.api = Fake()
        self.store = m.ReleaseArtifactStore.create('owner/repo', 'v1.1.0-rc1', 'a'*40, self.api)
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.source = Path(self.tmp.name) / 'source'
        self.source.write_bytes(b'payload')

    def test_create_and_roundtrip(self):
        self.assertTrue(self.api.release['draft'])
        self.assertTrue(self.api.release['prerelease'])
        row = self.store.put('cell.zip', self.source)
        self.assertEqual(self.store.put('cell.zip', self.source), row)
        self.assertEqual(self.api.uploads, 1)
        out = self.source.with_name('out')
        self.store.get('cell.zip', out, row['digest'])
        self.assertEqual(out.read_bytes(), b'payload')

    def test_conflict_and_published(self):
        self.store.put('cell.zip', self.source)
        self.source.write_bytes(b'changed')
        with self.assertRaises(ValueError):
            self.store.put('cell.zip', self.source)
        self.api.release['draft'] = False
        with self.assertRaises(ValueError):
            self.store.put('other.zip', self.source)
        self.assertEqual(self.api.uploads, 1)

    def test_corruption_preserves_destination(self):
        row = self.store.put('cell.zip', self.source)
        self.api.payload = b'corrupt'
        out = self.source.with_name('out')
        out.write_bytes(b'previous')
        with self.assertRaises(ValueError):
            self.store.get('cell.zip', out, row['digest'])
        self.assertEqual(out.read_bytes(), b'previous')
        self.assertEqual(set(Path(self.tmp.name).iterdir()), {self.source, out})

    def test_identity_and_names(self):
        with self.assertRaises(ValueError):
            self.store.put('../bad', self.source)
        self.api.release['target_commitish'] = 'b'*40
        with self.assertRaises(ValueError):
            self.store.put('cell.zip', self.source)
        self.assertEqual(self.api.uploads, 0)

    def test_reject_stable(self):
        with self.assertRaises(ValueError):
            m.ReleaseArtifactStore.create('owner/repo', 'v1.1.0', 'a'*40, self.api)

    def test_duplicate_create(self):
        with self.assertRaises(ValueError):
            m.ReleaseArtifactStore.create('owner/repo', 'v1.1.0-rc1', 'a'*40, self.api)

    def test_stable_storage_is_explicit_and_draft_only(self):
        api = Fake()
        store = m.ReleaseArtifactStore.create_stable('owner/repo', 'v1.1.0', 'a'*40, api)
        self.assertTrue(api.release['draft'])
        self.assertFalse(api.release['prerelease'])
        self.assertIn('stable build storage', api.release['body'])
        row = store.put('cell.zip', self.source)
        self.assertEqual(store.get('cell.zip', self.source.with_name('stable'), row['digest']).read_bytes(), b'payload')
        api.release['prerelease'] = True
        with self.assertRaises(ValueError):
            store.check_release()
        api.release['prerelease'] = False
        api.release['draft'] = False
        with self.assertRaises(ValueError):
            store.put('other.zip', self.source)
        with self.assertRaises(ValueError):
            m.ReleaseArtifactStore.create_stable('owner/repo', 'v1.1.0-rc1', 'a'*40, Fake())
