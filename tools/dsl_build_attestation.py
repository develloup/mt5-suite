#!/usr/bin/env python3
"""P34: independently verify the locked DSL build, runtime and YAML identities.

The attestation is a SHA-256 integrity record, NOT a cryptographic signature.
It is trusted only together with the protected CI baseline / Suite lock.
"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import re
import zipfile

HEX = re.compile(r'^[0-9a-f]{64}$')
INTERNAL = frozenset({'mt5-trading-common', 'mt5-trading-pipeline',
                      'mt5-trading-research', 'mt5-trading-models',
                      'mt5-trading-orchestrator'})


def sha(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def load(path: Path) -> dict:
    try:
        value = json.loads(Path(path).read_text(encoding='utf-8'))
    except (OSError, ValueError) as exc:
        raise ValueError(f'invalid DSL attestation input {path}: {exc}') from exc
    if not isinstance(value, dict):
        raise ValueError(f'non-object DSL attestation input: {path}')
    return value


def _hex(value: object, label: str) -> str:
    if not isinstance(value, str) or not HEX.fullmatch(value):
        raise ValueError(f'invalid DSL {label} digest')
    return value


def _runtime(runtime: dict) -> dict:
    if runtime.get('schema_version') != 1 or runtime.get('offline') is not True:
        raise ValueError('DSL runtime is not a validated offline environment')
    installed = runtime.get('installed')
    if not isinstance(installed, dict) or not INTERNAL.issubset(installed):
        raise ValueError('DSL runtime is missing compiler distributions')
    if not all(isinstance(name, str) and isinstance(version, str) and version for name, version in installed.items()):
        raise ValueError('DSL runtime has invalid installed versions')
    env = runtime.get('environment')
    if not isinstance(env, dict):
        raise ValueError('DSL runtime is missing wheel evidence')
    owned, external = env.get('suite_wheels'), env.get('external_wheels')
    if not isinstance(owned, dict) or set(owned) != INTERNAL or not isinstance(external, dict):
        raise ValueError('DSL runtime wheel set is invalid')
    for label, entries in (('suite', owned), ('external', external)):
        for name, digest in entries.items():
            if not isinstance(name, str) or not name:
                raise ValueError(f'invalid DSL {label} wheel name')
            _hex(digest, f'{label} wheel {name}')
    for field in ('base_environment_sha256', 'selection_manifest_sha256'):
        _hex(env.get(field), field)
    return {'installed': dict(sorted(installed.items())),
            'base_environment_sha256': env['base_environment_sha256'],
            'wheel_selection_sha256': env['selection_manifest_sha256'],
            'suite_wheels': dict(sorted(owned.items())),
            'external_wheels': dict(sorted(external.items()))}


def create(lock: dict, lock_digest: str, archive: Path, runtime_path: Path) -> dict:
    """Create attestation data from locked inputs and final verified outputs."""
    import importlib.util
    package = Path(__file__).with_name('package_dsl_release.py')
    spec = importlib.util.spec_from_file_location('dsl_attestation_packager', package)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    module.verify_archive(archive)
    runtime = _runtime(load(runtime_path))
    sources = {name: {'repository': lock['dsl_sources'][name]['repository'],
                      'commit': lock['dsl_sources'][name]['commit']}
               for name in ('models', 'orchestrations')}
    compilers = {name: lock['components'][name]['commit']
                 for name in ('common_py', 'pipeline_py', 'models_py', 'orchestrator_py', 'research_py')}
    with zipfile.ZipFile(archive) as z:
        exports = {key: hashlib.sha256(z.read(f'{repo}/dsl-export-manifest.json')).hexdigest()
                   for key, repo in (('models', 'mt5-models'), ('orchestrations', 'mt5-orchestrations'))}
        release_manifest = hashlib.sha256(z.read('dsl-release-manifest.json')).hexdigest()
    return {'schema_version': 1, 'version': lock['version'], 'lock_digest': lock_digest,
            'dsl_sources': sources, 'compiler_commits': compilers,
            'runtime_sha256': sha(runtime_path), 'runtime': runtime,
            'archive_sha256': sha(archive), 'configuration_count': 32,
            'release_manifest_sha256': release_manifest, 'export_manifest_sha256': exports}


def verify(lock: dict, lock_digest: str, archive: Path, runtime_path: Path, attestation_path: Path) -> dict:
    actual = load(attestation_path)
    expected = create(lock, lock_digest, archive, runtime_path)
    if actual != expected:
        differing = sorted(k for k in set(actual) | set(expected) if actual.get(k) != expected.get(k))
        raise ValueError('DSL build attestation differs from locked evidence: ' + ', '.join(differing))
    return actual
