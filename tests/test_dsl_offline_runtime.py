"""P32: DSL compiler runtime is sourced exclusively from validated Suite wheels."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('install_dsl_runtime', ROOT / 'tools' / 'install_dsl_runtime.py')
runtime = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runtime)


def fixture(root: Path):
    artifact = root / 'dsl-python'
    run = artifact / 'run'
    (run / 'dist').mkdir(parents=True)
    (run / 'wheelhouse').mkdir()
    versions = {name: '1.0.0' for name in runtime.INTERNAL}
    versions.update({'pyyaml': '6.0.2', 'numpy': '2.3.4', 'pandas': '2.3.3', 'python-dateutil': '2.9.0'})
    versions.update({'pip': '25.1'})
    (run / 'environment.json').write_text(json.dumps({'installed': [
        {'metadata': {'name': name, 'version': version}} for name, version in versions.items()
    ]}), encoding='utf-8')
    for name in runtime.INTERNAL:
        (run / 'dist' / f'{name.replace("-", "_")}-1.0.0-py3-none-any.whl').write_bytes(b'fake-suite-wheel')
    for name in set(versions) - runtime.INTERNAL - {'pip'}:
        version = versions[name]
        (run / 'wheelhouse' / f'{name.replace("-", "_")}-{version}-py3-none-any.whl').write_bytes(b'fake-external-wheel')
    return artifact, versions


class OfflineDslRuntimeP32(unittest.TestCase):
    def test_versions_from_validated_inspect(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact, expected = fixture(Path(tmp))
            versions, own, external, report = runtime.validate_inputs(artifact)
            self.assertEqual(versions, expected)
            self.assertEqual(set(own), runtime.INTERNAL)
            self.assertIn('pyyaml', external)
            self.assertEqual(report.name, 'environment.json')

    def test_rejects_wheel_not_in_validated_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact, _ = fixture(Path(tmp))
            bad = next((artifact / 'run' / 'wheelhouse').glob('numpy-*.whl'))
            bad.rename(bad.with_name('numpy-9.0-py3-none-any.whl'))
            with self.assertRaisesRegex(ValueError, 'not the validated'):
                runtime.validate_inputs(artifact)

    def test_rejects_missing_suite_wheel(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact, _ = fixture(Path(tmp))
            next((artifact / 'run' / 'dist').glob('mt5_trading_common-*.whl')).unlink()
            with self.assertRaisesRegex(ValueError, 'exactly five'):
                runtime.validate_inputs(artifact)

    def test_rejects_duplicate_wheel(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact, _ = fixture(Path(tmp))
            (artifact / 'run' / 'wheelhouse' / 'numpy-2.3.4-cp314-cp314-manylinux_x86_64.whl').write_bytes(b'bad')
            with self.assertRaisesRegex(ValueError, 'ambiguous wheels'):
                runtime.validate_inputs(artifact)

    def test_rejects_missing_validated_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            artifact, _ = fixture(Path(tmp))
            (artifact / 'run' / 'environment.json').unlink()
            with self.assertRaisesRegex(ValueError, 'exactly one'):
                runtime.validate_inputs(artifact)

    def test_compiler_install_uses_only_offline_pip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            artifact, expected = fixture(root)
            venv = root / 'dsl-venv'
            provenance = root / 'provenance.json'
            commands = []
            def create(env, directory):
                directory.mkdir()
                (directory / 'bin').mkdir()
            def run(args, **_):
                commands.append(args)
                return None
            def check_output(args, **_):
                commands.append(args)
                return json.dumps({'installed': [{'metadata': {'name': k, 'version': v}} for k, v in expected.items()]} )
            with patch.object(runtime.venv.EnvBuilder, 'create', autospec=True,
                              side_effect=lambda builder, directory: create(builder, directory)), \
                 patch.object(runtime.subprocess, 'run', side_effect=run), \
                 patch.object(runtime.subprocess, 'check_output', side_effect=check_output):
                result = runtime.install(artifact, venv, provenance)
            self.assertTrue(result['offline'])
            self.assertTrue(provenance.is_file())
            self.assertIn('--no-index', commands[0])
            self.assertIn('--only-binary=:all:', commands[0])
            self.assertEqual(len(commands), 3)
            self.assertFalse((root / 'dsl-venv-constraints.txt').exists())

    def test_rejects_unvalidated_installed_package(self):
        expected = {name: '1.0.0' for name in runtime.INTERNAL}
        rows = [{'metadata': {'name': name, 'version': '1.0.0'}} for name in runtime.INTERNAL]
        rows.append({'metadata': {'name': 'unvalidated', 'version': '1.0'}})
        with self.assertRaisesRegex(ValueError, 'differs from validated'):
            runtime.verify_installed({'installed': rows}, expected)

    def test_workflows_use_validated_offline_artifact(self):
        python = (ROOT / '.github/workflows/build-python.yml').read_text(encoding='utf-8')
        suite = (ROOT / '.github/workflows/build-suite.yml').read_text(encoding='utf-8')
        self.assertIn('args+=(--keep-wheelhouse)', python)
        self.assertIn('validation/run/wheelhouse/*.whl', python)
        self.assertIn('tools/install_dsl_runtime.py', suite)
        self.assertIn('dsl-venv/bin/python -I tools/run_dsl_release.py', suite)
        self.assertNotIn('dsl-requirements.txt', suite)
        self.assertNotIn('python -m pip install --disable-pip-version-check', suite)


if __name__ == '__main__':
    unittest.main()
