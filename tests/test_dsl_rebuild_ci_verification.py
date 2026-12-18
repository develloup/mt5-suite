"""P36 CI preflight, offline wheel evidence and workflow contract tests."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from dsl_release_fixture import write_dsl_zip, write_dsl_attestation

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('dsl_p36', ROOT / 'tools/verify_dsl_rebuild_ci.py')
p36 = importlib.util.module_from_spec(spec)
spec.loader.exec_module(p36)


class VerifyDslRebuildCiP36(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.lock = p36.mf.freeze(p36.mf.read(ROOT / 'suite.json'), 'a' * 40, lambda *_: 'b' * 40)
        # Simulate a stable published release (as opposed to a development RC).
        self.lock['version'] = 'v1.0.0'
        self.lock['verification'] = {'upgrade_from': None}
        self.lock_path = self.root / 'suite.lock.json'
        p36.mf.write(self.lock_path, self.lock)
        self.release = self.root / 'release'
        self.release.mkdir()
        write_dsl_zip(self.release / 'marketforge-v1.0.0-dsl-configurations.zip')
        write_dsl_attestation(self.release, self.lock)
        for suffix in ('dsl-python-runtime.json', 'dsl-build-attestation.json'):
            (self.release / suffix).rename(self.release / ('marketforge-v1.0.0-' + suffix))
        self.runtime = self.release / 'marketforge-v1.0.0-dsl-python-runtime.json'
        self.run = self.root / 'run.json'
        self.run.write_text(json.dumps({'id': 12345, 'name': 'Release Suite', 'status': 'completed',
                                        'conclusion': 'success', 'repository': {'full_name': 'develloup/mt5-suite'}}))

    def verify(self, **changes):
        args = dict(lock_path=self.lock_path, published_dir=self.release, tag='v1.0.0',
                    checkout_sha='a' * 40, run_metadata_path=self.run, repository='develloup/mt5-suite')
        args.update(changes)
        return p36.validate_release(**args)

    def test_valid_published_release_is_accepted(self):
        lock, evidence = self.verify()
        self.assertEqual(lock['version'], 'v1.0.0')
        self.assertEqual(evidence['configuration_count'], 32)

    def test_rc_tag_and_wrong_commit_are_rejected(self):
        with self.assertRaisesRegex(ValueError, 'stable Suite lock'):
            self.verify(tag='v1.0.0-rc2')
        with self.assertRaisesRegex(ValueError, 'pinned Suite commit'):
            self.verify(checkout_sha='f' * 40)

    def test_selected_build_run_must_be_successful_and_same_repository(self):
        data = json.loads(self.run.read_text())
        for modification, phrase in [({'conclusion': 'failure'}, 'not successful'),
                                      ({'name': 'Some Other Workflow'}, 'not a Suite build'),
                                      ({'repository': {'full_name': 'someone/else'}}, 'different repository'),
                                      ({'id': 0}, 'invalid build run ID')]:
            changed = {**data, **modification}
            self.run.write_text(json.dumps(changed))
            with self.subTest(modification=modification), self.assertRaisesRegex(ValueError, phrase):
                self.verify()
        self.run.write_text(json.dumps(data))

    def test_missing_or_modified_published_artifact_fails_before_wheels(self):
        archive = self.release / 'marketforge-v1.0.0-dsl-configurations.zip'
        archive.write_bytes(b'not the published archive')
        with self.assertRaises((ValueError, __import__('zipfile').BadZipFile)):
            self.verify()

    def test_offline_wheel_evidence_matches_published_runtime(self):
        artifact = self.root / 'wheelhouse'
        artifact.mkdir()
        report = artifact / 'environment.json'
        report.write_bytes(b'validated-base')
        selection = artifact / 'dsl-wheelhouse-selection.json'
        selection.write_bytes(b'validated-selection')
        owned = artifact / 'owned.whl'
        external = artifact / 'external.whl'
        owned.write_bytes(b'suite-wheel')
        external.write_bytes(b'external-wheel')
        record = p36.attestation.load(self.runtime)
        # Published provenance is not modified by this test; we swap the
        # results of the independent hash source with test fixture bytes.
        expected = p36.attestation._runtime(record)
        fake_owned = {name: ('1.0', owned) for name in expected['suite_wheels']}
        fake_external = {name: ('1.0', external) for name in expected['external_wheels']}
        evidence = {
            'suite_wheels': {name: p36.runtime.sha256(owned) for name in fake_owned},
            'external_wheels': {name: p36.runtime.sha256(external) for name in fake_external},
            'base_environment_sha256': p36.runtime.sha256(report),
            'wheel_selection_sha256': p36.runtime.sha256(selection),
        }
        with patch.object(p36.runtime, 'validate_inputs', return_value=({}, fake_owned, fake_external, report)), \
             patch.object(p36.runtime, 'verify_selection_manifest') as selection_checked, \
             patch.object(p36.attestation, '_runtime', return_value=evidence):
            p36.verify_wheelhouse(artifact, self.runtime)
            selection_checked.assert_called_once()
            fake_external['unexpected'] = ('1.0', external)
            with self.assertRaisesRegex(ValueError, 'wheelhouse differs'):
                p36.verify_wheelhouse(artifact, self.runtime)

    def test_checkout_outputs_derived_only_from_locked_entries(self):
        output = self.root / 'github-output'
        p36.github_outputs(self.lock, output)
        lines = dict(line.split('=', 1) for line in output.read_text().splitlines())
        self.assertEqual(lines['dsl_models_ref'], 'b' * 40)
        self.assertEqual(lines['common_py_ref'], 'b' * 40)
        self.assertIn('-base', lines['wheelhouse_artifact'])
        self.assertEqual(len(lines), 22)

    def test_isolated_entrypoint_and_workflow_contract(self):
        import subprocess
        import sys
        result = subprocess.run([sys.executable, '-I', str(ROOT / 'tools/verify_dsl_rebuild_ci.py'), '--help'],
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        workflow = (ROOT / '.github/workflows/rebuild-dsl-release.yml').read_text()
        for required in ('workflow_dispatch:', '--require-selection', 'verify_dsl_rebuild_ci.py',
                         'rebuild_dsl_release.py', 'gh release download', 'retain_dsl_wheelhouse.py',
                         'GITHUB_STEP_SUMMARY'):
            self.assertIn(required, workflow)
        self.assertNotIn('pip install ', workflow)


if __name__ == '__main__':
    unittest.main()
