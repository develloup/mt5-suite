"""P33: offline dependency closure and immutable wheel selection contract."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]

def load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / 'tools' / f'{name}.py')
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj

import sys
sys.path.insert(0, str(ROOT / 'tools'))
runtime = load('install_dsl_runtime')
pruner = load('minimize_dsl_wheelhouse')


def setup(root: Path):
    artifact = root / 'validation'
    run = artifact / 'run'
    (run / 'dist').mkdir(parents=True)
    (run / 'wheelhouse').mkdir()
    versions = {name: '1.0' for name in runtime.INTERNAL}
    versions.update({'pyyaml': '6.0', 'numpy': '2.0', 'unused': '8.0', 'pip': '25.0'})
    (run / 'environment.json').write_text(json.dumps({'installed': [
        {'metadata': {'name': n, 'version': v}} for n, v in versions.items()
    ]}), encoding='utf-8')
    owned = {}
    for name in runtime.INTERNAL:
        path = run / 'dist' / f'{name.replace("-", "_")}-1.0-py3-none-any.whl'
        path.write_bytes(name.encode())
        owned[name] = path
    external = {}
    for name, version in [('pyyaml', '6.0'), ('numpy', '2.0'), ('unused', '8.0')]:
        path = run / 'wheelhouse' / f'{name}-{version}-py3-none-any.whl'
        path.write_bytes(name.encode())
        external[name] = path
    return artifact, versions, owned, external


def pip_plan(owned: dict, external: dict, *, select=('numpy', 'pyyaml')):
    records = []
    for name in sorted(owned):
        records.append({'metadata': {'name': name, 'version': '1.0'},
                        'download_info': {'url': owned[name].resolve().as_uri()}})
    for name in select:
        version = '2.0' if name == 'numpy' else '6.0'
        records.append({'metadata': {'name': name, 'version': version},
                        'download_info': {'url': external[name].resolve().as_uri()}})
    return {'install': records}


class MinimizedWheelhouseP33(unittest.TestCase):
    def test_dependency_closure_from_local_pip_plan(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact, versions, owned, external = setup(Path(tmp))
            result = pruner.selected_from_report(pip_plan(owned, external),
                                                 {n: ('1.0', p) for n, p in owned.items()},
                                                 {n: (versions[n], p) for n, p in external.items()}, versions)
            self.assertEqual(result, {'pyyaml', 'numpy'})

    def test_rejects_unvalidated_or_network_dependencies(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, versions, owned, external = setup(Path(tmp))
            o = {n: ('1.0', p) for n, p in owned.items()}
            e = {n: (versions[n], p) for n, p in external.items()}
            plan = pip_plan(owned, external)
            plan['install'][-1]['download_info']['url'] = 'https://example.org/pyyaml.whl'
            with self.assertRaisesRegex(ValueError, 'nonlocal'):
                pruner.selected_from_report(plan, o, e, versions)
            plan = pip_plan(owned, external)
            plan['install'][-1]['metadata']['version'] = '99.0'
            with self.assertRaisesRegex(ValueError, 'nonvalidated'):
                pruner.selected_from_report(plan, o, e, versions)

    def test_rejects_plan_missing_suite_or_other_wheel(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, versions, owned, external = setup(Path(tmp))
            o = {n: ('1.0', p) for n, p in owned.items()}
            e = {n: (versions[n], p) for n, p in external.items()}
            plan = pip_plan(owned, external)
            plan['install'] = [row for row in plan['install'] if row['metadata']['name'] != 'mt5-trading-common']
            with self.assertRaisesRegex(ValueError, 'missing Suite'):
                pruner.selected_from_report(plan, o, e, versions)
            plan = pip_plan(owned, external)
            plan['install'][-1]['download_info']['url'] = external['unused'].resolve().as_uri()
            with self.assertRaisesRegex(ValueError, 'outside the validated input'):
                pruner.selected_from_report(plan, o, e, versions)

    def test_minimization_is_deterministic_and_hash_verified(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact, _, owned, external = setup(Path(tmp))
            def fake_run(args, **kwargs):
                self.assertIn('--dry-run', args)
                self.assertIn('--no-index', args)
                self.assertIn('--ignore-installed', args)
                self.assertIn('--constraint', args)
                report_path = Path(args[args.index('--report') + 1])
                report_path.write_text(json.dumps(pip_plan(owned, external)), encoding='utf-8')
            with patch.object(pruner.subprocess, 'run', side_effect=fake_run):
                manifest = pruner.reduce_wheelhouse(artifact)
            self.assertEqual(manifest['source_wheels'], 3)
            self.assertEqual(manifest['removed_wheels'], 1)
            self.assertFalse(external['unused'].exists())
            versions, suite, remainder, report = runtime.validate_inputs(artifact)
            self.assertIsNotNone(runtime.verify_selection_manifest(report, suite, remainder, required=True))
            external['numpy'].write_bytes(b'corrupt')
            with self.assertRaisesRegex(ValueError, 'hash/version mismatch'):
                runtime.verify_selection_manifest(report, suite, remainder, required=True)

    def test_failure_is_nondestructive(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact, _, owned, external = setup(Path(tmp))
            def fail(args, **kwargs):
                raise pruner.subprocess.CalledProcessError(1, args)
            with patch.object(pruner.subprocess, 'run', side_effect=fail):
                with self.assertRaises(pruner.subprocess.CalledProcessError):
                    pruner.reduce_wheelhouse(artifact)
            self.assertTrue(all(path.exists() for path in external.values()))
            self.assertFalse((artifact / 'run' / pruner.MANIFEST).exists())

    def test_selection_is_required_for_ci_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact, _, _, _ = setup(Path(tmp))
            _, owned, external, report = runtime.validate_inputs(artifact)
            self.assertIsNone(runtime.verify_selection_manifest(report, owned, external))
            with self.assertRaisesRegex(ValueError, 'missing required'):
                runtime.verify_selection_manifest(report, owned, external, required=True)

    def test_ci_prunes_base_only_and_requires_verified_selection(self):
        python_workflow = (ROOT / '.github/workflows/build-python.yml').read_text(encoding='utf-8')
        suite_workflow = (ROOT / '.github/workflows/build-suite.yml').read_text(encoding='utf-8')
        self.assertIn('tools/minimize_dsl_wheelhouse.py --artifact validation', python_workflow)
        self.assertIn('"${{ matrix.profile }}" == "base"', python_workflow)
        self.assertIn('--require-selection', suite_workflow)


if __name__ == '__main__':
    unittest.main()
