import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from artifact_archive import pack
from artifact_store import fingerprint, ReleaseArtifactStore
from cell_provenance import write_record
from cell_resume import reusable_cell
from release_lock import ASSET


class CellResumeTests(unittest.TestCase):
    def test_decisions(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            lock_path = root / 'lock.json'
            lock_path.write_text('{}')
            lock = {'suite_commit': 'a' * 40}
            env = {'python': '3.14'}
            name = 'marketforge-python-linux.zip'
            stage = root / 'stage'
            stage.mkdir()
            (stage / 'payload').write_text('test')
            deps = {ASSET: fingerprint(lock_path)}
            write_record(stage, lock=lock, cell=name.removesuffix('.zip'),
                         environment=env, dependencies=deps)
            archive = root / name
            pack(stage, archive)
            def metadata(path, key, asset_id):
                return dict(name=key, id=asset_id, state='uploaded',
                            size=path.stat().st_size, digest=fingerprint(path))
            rows = {ASSET: metadata(lock_path, ASSET, 1)}
            store = Mock()
            store.assets.side_effect = lambda: {k: dict(v) for k, v in rows.items()}
            store.verify_metadata.side_effect = ReleaseArtifactStore.verify_metadata
            store.get.side_effect = lambda n, dst, digest: dst.write_bytes(archive.read_bytes())
            with patch('cell_resume.validate_lock', return_value=lock):
                def check(environment=env):
                    return reusable_cell(store, name, lock_path, environment=environment)
                self.assertIsNone(check())
                store.get.assert_not_called()
                rows[name] = metadata(archive, name, 2)
                self.assertEqual(check()['digest'], fingerprint(archive))
                with self.assertRaises(ValueError):
                    check({'python': '3.15'})
                (stage / 'payload').write_text('tampered')
                pack(stage, archive)
                rows[name] = metadata(archive, name, 2)
                with self.assertRaises(ValueError):
                    check()
                store.check_release.side_effect = ValueError('Published RC is immutable')
                with self.assertRaisesRegex(ValueError, 'immutable'):
                    check()
            store.put.assert_not_called()
