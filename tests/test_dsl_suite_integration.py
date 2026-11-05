"""Lock, workflow and release-stage contracts for the P30 DSL pipeline."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / (name + '.py'))
    result = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(result)
    return result


mf = load('marketforge')


class DslSuiteP30(unittest.TestCase):
    def test_manifest_freezes_dsl_repositories(self):
        manifest = mf.read(ROOT / 'suite.json')
        calls = []
        lock = mf.freeze(manifest, 'a' * 40, lambda repo, ref: (calls.append((repo, ref)) or 'b' * 40))
        self.assertEqual({key: entry['commit'] for key, entry in lock['dsl_sources'].items()},
                         {'models': 'b' * 40, 'orchestrations': 'b' * 40})
        self.assertEqual(len(calls), 11)
        self.assertEqual(mf.outputs(lock)['dsl_models_ref'], 'b' * 40)
        self.assertEqual(mf.outputs(lock)['dsl_orchestrations_ref'], 'b' * 40)

    def test_missing_or_unsafe_dsl_contract_fails(self):
        manifest = mf.read(ROOT / 'suite.json')
        with self.assertRaisesRegex(ValueError, 'DSL source'):
            mf.validate({**manifest, 'dsl_sources': {}})
        for name, replacement in (('path', '../escape'), ('repository', 'not-a-repository')):
            altered = json.loads(json.dumps(manifest))
            altered['dsl_sources']['models'][name] = replacement
            with self.subTest(name=name), self.assertRaises(ValueError):
                mf.validate(altered)

    def test_workflow_compiles_after_validated_wheels_and_gates_assembly(self):
        suite = (ROOT / '.github/workflows/build-suite.yml').read_text()
        self.assertIn('needs: [baseline, python]', suite)
        self.assertIn('marketforge-python-${{ needs.baseline.outputs.linux_runner }}-${{ needs.baseline.outputs.tool_python }}-base', suite)
        self.assertIn('python -I tools/run_dsl_release.py', suite)
        self.assertIn('needs: [baseline, python, cpp, dsl, packages, verify]', suite)
        self.assertIn('name: marketforge-dsl', suite)

    def test_locked_checkout_detects_wrong_commit(self):
        import sys
        with patch.dict(sys.modules, {'marketforge': mf}):
            runner = load('run_dsl_release')
        manifest = mf.read(ROOT / 'suite.json')
        lock = mf.freeze(manifest, 'a' * 40, lambda *_: 'b' * 40)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            checkout = root / lock['dsl_sources']['models']['path']
            checkout.mkdir(parents=True)
            with patch.object(runner.subprocess, 'check_output', return_value='c' * 40):
                with self.assertRaisesRegex(ValueError, 'not pinned'):
                    runner.locked_checkout(lock, 'models', root)


if __name__ == '__main__':
    unittest.main()
