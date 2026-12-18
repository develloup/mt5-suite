import sys
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import finalize_rc as f
from artifact_archive import pack
from artifact_store import fingerprint, ReleaseArtifactStore


class FinalizeTests(unittest.TestCase):
    def test_publication_gate(self):
        lock = {'version': 'v1.1.0-rc1', 'build': {'linux_runner': 'linux', 'windows_runner': 'windows'},
                'python': {'supported_versions': ['3.14'], 'profiles': ['base']}}
        cells = f.mf.expected_cells(lock)
        names = [f.ASSET, 'marketforge-dsl-runtime.zip'] + [n + '.zip' for n in cells]
        digest = 'sha256:' + 'a'*64
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); folder = root / 'evidence'; folder.mkdir()
            f.mf.write(folder / 'suite.lock.json', lock)
            f.mf.write(folder / 'summary.json', {'success': True, 'version': lock['version'], 'lock_digest': f.mf.digest(lock), 'cells': cells})
            f.mf.write(folder / 'release-assets.json', dict.fromkeys(names, digest))
            f.mf.write(folder / 'SHA256SUMS.json', {p.name: f.mf.file_sha256(p) for p in folder.iterdir()})
            archive = root / 'evidence.zip'; pack(folder, archive)
            evidence_digest = fingerprint(archive)
            rows = {name: dict(name=name, id=i+1, size=1, state='uploaded', digest=digest) for i, name in enumerate(names)}
            rows[f.EVIDENCE] = dict(name=f.EVIDENCE, id=100, size=archive.stat().st_size, state='uploaded', digest=evidence_digest)
            store = Mock(); store.assets.return_value = rows
            store.verify_metadata.side_effect = ReleaseArtifactStore.verify_metadata
            store.get.side_effect = lambda name, path, digest: path.write_bytes(archive.read_bytes())
            store.check_release.return_value = {'draft': False}
            store.endpoint = 'release'
            for name in names:
                row = rows.pop(name)
                with self.assertRaises(ValueError):
                    f.finalize(store, lock, digest, evidence_digest)
                rows[name] = row
            with self.assertRaises(ValueError):
                f.finalize(store, lock, digest, digest)
            row = rows[names[-1]]; row['digest'] = 'sha256:' + 'b'*64
            with self.assertRaises(ValueError):
                f.finalize(store, lock, digest, evidence_digest)
            row['digest'] = digest
            store.api.request.assert_not_called()
            self.assertEqual(f.validate_evidence(store, lock, digest, evidence_digest)[f.EVIDENCE][2], evidence_digest)
            store.api.request.assert_not_called()
            f.finalize(store, lock, digest, evidence_digest)
            store.api.request.assert_called_once_with('release', 'PATCH', {'draft': False, 'prerelease': True, 'make_latest': 'false'})
