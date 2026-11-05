"""P31: ZIP contents must survive independent release-time verification."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

from dsl_release_fixture import write_dsl_zip

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mf = load('marketforge')


class DslArchiveIntegrityP31(unittest.TestCase):
    def test_authentic_archive_accepted_by_isolated_collector_verifier(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'dsl.zip'
            digest = write_dsl_zip(file)
            report = mf.verify_dsl_archive(file)
            self.assertEqual(report['configuration_count'], 32)
            self.assertEqual(report['files'], 35)
            self.assertEqual(report['sha256'], digest)

    def test_forged_outer_sha_does_not_mask_corrupted_yaml(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'dsl.zip'
            write_dsl_zip(file)
            with zipfile.ZipFile(file) as archive:
                data = {n: archive.read(n) for n in archive.namelist()}
            key = next(n for n in data if n.endswith('.yaml'))
            data[key] += b'\ncorrupted: true\n'
            with zipfile.ZipFile(file, 'w') as archive:
                for name, content in sorted(data.items()):
                    archive.writestr(name, content)
            # Updating the outer checksum alone must not make release valid.
            self.assertEqual(len(hashlib.sha256(file.read_bytes()).hexdigest()), 64)
            with self.assertRaisesRegex(ValueError, 'YAML hash'):
                mf.verify_dsl_archive(file)

    def test_forged_export_manifest_rejected_against_release_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'dsl.zip'
            write_dsl_zip(file)
            with zipfile.ZipFile(file) as archive:
                data = {n: archive.read(n) for n in archive.namelist()}
            manifest = 'mt5-models/dsl-export-manifest.json'
            value = json.loads(data[manifest])
            value['language'] = 'orsl'
            data[manifest] = json.dumps(value).encode()
            with zipfile.ZipFile(file, 'w') as archive:
                for name, content in sorted(data.items()):
                    archive.writestr(name, content)
            with self.assertRaisesRegex(ValueError, 'manifest hash'):
                mf.verify_dsl_archive(file)

    def test_invalid_zip_and_extra_entry_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / 'dsl.zip'
            file.write_bytes(b'not a zip')
            with self.assertRaisesRegex(ValueError, 'ZIP'):
                mf.verify_dsl_archive(file)
            file.unlink()
            write_dsl_zip(file)
            with zipfile.ZipFile(file, 'a') as archive:
                archive.writestr('unexpected.txt', 'not in manifest')
            with self.assertRaisesRegex(ValueError, '35 unique'):
                mf.verify_dsl_archive(file)

    def test_runner_and_release_staging_enforce_same_verifier(self):
        runner = (ROOT / 'tools/run_dsl_release.py').read_text()
        collector = (ROOT / 'tools/marketforge.py').read_text()
        staging = (ROOT / 'tools/release_suite.py').read_text()
        self.assertIn('verify_archive(archive)', runner)
        self.assertIn('verify_dsl_archive(dsl_archive)', collector)
        self.assertIn('mf.verify_dsl_archive(dsl_archive)', staging)


if __name__ == '__main__':
    unittest.main()
