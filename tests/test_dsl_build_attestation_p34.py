"""P34 end-to-end lock/compiler/runtime/configuration attestation contracts."""
from __future__ import annotations

import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

from dsl_release_fixture import write_dsl_zip, write_dsl_attestation

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / (name + '.py'))
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


attest = load('dsl_build_attestation')
mf = load('marketforge')


class DslBuildAttestationP34(unittest.TestCase):
    def setUp(self):
        manifest = mf.read(ROOT / 'suite.json')
        self.lock = mf.freeze(manifest, 'a' * 40, lambda *_: 'b' * 40)
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.folder = Path(self.temp.name)
        self.archive = self.folder / f"marketforge-{self.lock['version']}-dsl-configurations.zip"
        write_dsl_zip(self.archive)
        write_dsl_attestation(self.folder, self.lock)
        self.runtime = self.folder / 'dsl-python-runtime.json'
        self.record = self.folder / 'dsl-build-attestation.json'

    def verify(self, lock=None):
        lock = lock or self.lock
        return attest.verify(lock, mf.digest(lock), self.archive, self.runtime, self.record)

    def test_valid_attestation_rechecks_all_source_and_runtime_identities(self):
        result = self.verify()
        self.assertEqual(result['configuration_count'], 32)
        self.assertEqual(set(result['dsl_sources']), {'models', 'orchestrations'})
        self.assertEqual(set(result['compiler_commits']), {'common_py', 'pipeline_py', 'models_py',
                                                            'orchestrator_py', 'research_py'})
        self.assertEqual(result['runtime_sha256'], attest.sha(self.runtime))
        self.assertEqual(result['archive_sha256'], attest.sha(self.archive))
        self.assertEqual(set(result['export_manifest_sha256']), {'models', 'orchestrations'})
        self.assertEqual(mf.verify_dsl_attestation(self.lock, self.folder), result)

    def test_different_source_and_compiler_commits_rejected(self):
        for section, key in (('dsl_sources', 'models'), ('dsl_sources', 'orchestrations'),
                             ('components', 'pipeline_py'), ('components', 'orchestrator_py')):
            wrong = copy.deepcopy(self.lock)
            wrong[section][key]['commit'] = 'c' * 40
            with self.subTest(section=section, key=key), self.assertRaisesRegex(ValueError, 'attestation differs'):
                self.verify(wrong)

    def test_runtime_changes_and_compiler_versions_rejected(self):
        original = self.runtime.read_bytes()
        runtime = json.loads(original)
        cases = [lambda x: x['installed'].__setitem__('mt5-trading-pipeline', '99.0'),
                 lambda x: x['environment']['suite_wheels'].__setitem__('mt5-trading-common', 'f' * 64),
                 lambda x: x['environment'].__setitem__('selection_manifest_sha256', 'e' * 64)]
        for change in cases:
            value = copy.deepcopy(runtime)
            change(value)
            self.runtime.write_text(json.dumps(value), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'attestation differs'):
                self.verify()
        self.runtime.write_bytes(original)
        self.verify()

    def test_missing_or_invalid_runtime_rejected(self):
        original = self.runtime.read_bytes()
        runtime = json.loads(original)
        del runtime['installed']['mt5-trading-common']
        self.runtime.write_text(json.dumps(runtime), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'compiler distributions'):
            self.verify()
        self.runtime.write_bytes(original)
        self.runtime.unlink()
        with self.assertRaisesRegex(ValueError, 'invalid DSL attestation input'):
            self.verify()

    def test_archive_or_attestation_tampering_rejected(self):
        record = json.loads(self.record.read_text())
        record['configuration_count'] = 31
        self.record.write_text(json.dumps(record), encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'attestation differs'):
            self.verify()
        write_dsl_attestation(self.folder, self.lock)
        self.archive.write_bytes(b'corrupted')
        with self.assertRaisesRegex(Exception, 'ZIP'):
            self.verify()

    def test_workflow_and_release_gates_mandate_attestation(self):
        workflow = (ROOT / '.github/workflows/build-suite.yml').read_text()
        runner = (ROOT / 'tools/run_dsl_release.py').read_text()
        collector = (ROOT / 'tools/marketforge.py').read_text()
        release = (ROOT / 'tools/release_suite.py').read_text()
        self.assertIn('--runtime-provenance dsl-python-runtime.json', workflow)
        self.assertIn('dsl-build-attestation.json', runner)
        self.assertIn('verify_dsl_attestation(lock, folder)', collector)
        self.assertIn('mf.verify_dsl_attestation(lock, dsl)', release)
        self.assertIn("dsl-build-attestation.json', dsl / 'dsl-build-attestation.json'", release)


if __name__ == '__main__':
    unittest.main()
