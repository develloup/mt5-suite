"""P35 published DSL release reproducibility tests without network or training."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dsl_release_fixture import write_dsl_zip, write_dsl_attestation

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dsl_p35', ROOT / 'tools/rebuild_dsl_release.py')
p35 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p35)
mf = p35.mf


class RebuildDslReleaseP35(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.lock = mf.freeze(mf.read(ROOT / 'suite.json'), 'a' * 40, lambda *_: 'b' * 40)
        self.lock_path = self.root / 'lock.json'
        mf.write(self.lock_path, self.lock)
        self.published = self.root / 'published'
        self.published.mkdir()
        self.archive = self.published / f"marketforge-{self.lock['version']}-dsl-configurations.zip"
        write_dsl_zip(self.archive)
        write_dsl_attestation(self.published, self.lock)
        self.runtime = self.published / 'dsl-python-runtime.json'
        self.attestation = self.published / 'dsl-build-attestation.json'
        self.output = self.root / 'rebuilt'

    def args(self):
        return (self.lock_path, self.archive, self.runtime, self.attestation, self.root, self.output)

    def simulated_compiler(self, lock_path, output, checkout_root, runtime):
        output.mkdir()
        (output / self.archive.name).write_bytes(self.archive.read_bytes())
        (output / 'dsl-python-runtime.json').write_bytes(runtime.read_bytes())
        (output / 'dsl-build-attestation.json').write_bytes(self.attestation.read_bytes())
        return {'success': True}

    def test_identical_rebuild_passes_and_reports_sha(self):
        with patch.object(p35, 'build_release', side_effect=self.simulated_compiler):
            result = p35.rebuild(*self.args(), environment_check=False)
        self.assertEqual(result['configuration_count'], 32)
        self.assertEqual(result['archive_sha256'], p35.attestation.sha(self.archive))

    def test_published_asset_tampering_stops_before_compilation(self):
        self.runtime.write_text(self.runtime.read_text() + '\n')
        with patch.object(p35, 'build_release') as build, self.assertRaisesRegex(ValueError, 'attestation differs'):
            p35.rebuild(*self.args(), environment_check=False)
        build.assert_not_called()
        self.assertFalse(self.output.exists())

    def test_lock_commit_mismatch_stops_before_compilation(self):
        wrong = json.loads(self.lock_path.read_text())
        wrong['dsl_sources']['models']['commit'] = 'c' * 40
        mf.write(self.lock_path, wrong)
        with patch.object(p35, 'build_release') as build, self.assertRaisesRegex(ValueError, 'attestation differs'):
            p35.rebuild(*self.args(), environment_check=False)
        build.assert_not_called()

    def test_modified_rebuild_zip_is_rejected(self):
        def modified(*args):
            self.simulated_compiler(*args)
            path = self.output / self.archive.name
            path.write_bytes(b'not a zip')
        with patch.object(p35, 'build_release', side_effect=modified), self.assertRaisesRegex(ValueError, 'ZIP'):
            p35.rebuild(*self.args(), environment_check=False)

    def test_modified_rebuild_attestation_is_rejected(self):
        def modified(*args):
            self.simulated_compiler(*args)
            report = self.output / 'dsl-build-attestation.json'
            value = json.loads(report.read_text())
            value['configuration_count'] = 31
            mf.write(report, value)
        with patch.object(p35, 'build_release', side_effect=modified), self.assertRaisesRegex(ValueError, 'attestation differs'):
            p35.rebuild(*self.args(), environment_check=False)

    def test_reused_output_directory_is_rejected(self):
        self.output.mkdir()
        with patch.object(p35, 'build_release') as build, self.assertRaisesRegex(ValueError, 'already exists'):
            p35.rebuild(*self.args(), environment_check=False)
        build.assert_not_called()

    def test_runtime_versions_and_additions_are_rejected(self):
        record = p35.attestation.load(self.runtime)
        expected = record['installed']
        with patch.object(p35, 'installed_distributions', return_value={**expected, 'extra': '1'}):
            with self.assertRaisesRegex(ValueError, 'extra='):
                p35.verify_environment(self.runtime)
        changed = {**expected, 'mt5-trading-common': '99.0'}
        with patch.object(p35, 'installed_distributions', return_value=changed):
            with self.assertRaisesRegex(ValueError, 'versions='):
                p35.verify_environment(self.runtime)
        with patch.object(p35, 'installed_distributions', return_value=expected):
            p35.verify_environment(self.runtime)

    def test_runtime_check_runs_before_build(self):
        with patch.object(p35, 'installed_distributions', return_value={}):
            with patch.object(p35, 'build_release') as build, self.assertRaisesRegex(ValueError, 'environment differs'):
                p35.rebuild(*self.args())
            build.assert_not_called()

    def test_isolated_entrypoint_help(self):
        import subprocess
        result = subprocess.run([__import__('sys').executable, '-I', str(ROOT / 'tools/rebuild_dsl_release.py'), '--help'],
                                capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--published-archive', result.stdout)


if __name__ == '__main__':
    unittest.main()
