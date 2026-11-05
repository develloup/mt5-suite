#!/usr/bin/env python3
"""Install the P32 DSL runner from the validated Suite base wheelhouse, offline.

The Python validation job built this wheelhouse in a fresh environment and
verified its base runtime with pip check.  This tool never invokes a package
index, and rejects any distribution version absent from that runtime report.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import venv


INTERNAL = frozenset({
    'mt5-trading-common', 'mt5-trading-pipeline', 'mt5-trading-research',
    'mt5-trading-models', 'mt5-trading-orchestrator',
})
BOOTSTRAP = frozenset({'pip', 'setuptools', 'wheel'})


def normalize(name: str) -> str:
    return re.sub(r'[-_.]+', '-', name).lower()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b''):
            digest.update(chunk)
    return digest.hexdigest()


def validated_versions(report: Path) -> dict[str, str]:
    data = json.loads(report.read_text(encoding='utf-8'))
    records = data.get('installed')
    if not isinstance(records, list):
        raise ValueError('validated pip inspect report lacks installed records')
    versions: dict[str, str] = {}
    for row in records:
        metadata = row.get('metadata') if isinstance(row, dict) else None
        if not isinstance(metadata, dict):
            raise ValueError('malformed distribution metadata in validated runtime')
        name, version = metadata.get('name'), metadata.get('version')
        if not isinstance(name, str) or not isinstance(version, str) or not version:
            raise ValueError('invalid name/version in validated runtime')
        name = normalize(name)
        if name in versions:
            raise ValueError(f'duplicate distribution in validated runtime: {name}')
        versions[name] = version
    if not INTERNAL.issubset(versions):
        raise ValueError(f'validated runtime lacks Suite distributions: {sorted(INTERNAL - versions.keys())}')
    return versions


def wheels(directory: Path) -> dict[str, tuple[str, Path]]:
    if not directory.is_dir():
        raise ValueError(f'missing wheel directory: {directory}')
    result = {}
    for path in sorted(directory.glob('*.whl')):
        if path.is_symlink():
            raise ValueError(f'symlink wheel not allowed: {path}')
        parts = path.name[:-4].split('-')
        if len(parts) < 5:
            raise ValueError(f'invalid wheel filename: {path.name}')
        name, version = normalize(parts[0]), parts[1]
        # Multiple platform tags for the same distribution are not expected
        # in the single Linux / Python base-profile artifact.
        if name in result:
            raise ValueError(f'ambiguous wheels for distribution: {name}')
        result[name] = (version, path)
    if not result:
        raise ValueError(f'no wheels in {directory}')
    return result


def validate_inputs(artifact: Path) -> tuple[dict[str, str], dict[str, tuple[str, Path]], dict[str, tuple[str, Path]], Path]:
    reports = list(artifact.rglob('environment.json'))
    if len(reports) != 1:
        raise ValueError('expected exactly one validated environment.json')
    report = reports[0]
    root = report.parent
    versions = validated_versions(report)
    # Suite wheels live under the individual project dist directories.
    owned: dict[str, tuple[str, Path]] = {}
    for candidate in sorted((root / 'dist').rglob('*.whl')):
        parts = candidate.name[:-4].split('-')
        if len(parts) < 5:
            raise ValueError(f'invalid Suite wheel filename: {candidate.name}')
        name, version = normalize(parts[0]), parts[1]
        if name in owned:
            raise ValueError(f'duplicate Suite wheel: {name}')
        owned[name] = (version, candidate)
    if set(owned) != INTERNAL:
        raise ValueError(f'expected exactly five Suite wheels, found: {sorted(owned)}')
    external = wheels(root / 'wheelhouse')
    for name, (version, _) in {**external, **owned}.items():
        if name not in versions or version != versions[name]:
            raise ValueError(f'wheel is not the validated distribution/version: {name}=={version}')
    return versions, owned, external, report


def verify_installed(inspect: dict, expected: dict[str, str]) -> dict[str, str]:
    records = inspect.get('installed')
    if not isinstance(records, list):
        raise ValueError('installed runtime pip inspect missing installed records')
    result = {}
    for row in records:
        metadata = row.get('metadata', {})
        name, version = normalize(metadata.get('name', '')), metadata.get('version')
        if name in result:
            raise ValueError(f'duplicate installed runtime distribution: {name}')
        if name not in BOOTSTRAP:
            if name not in expected or expected[name] != version:
                raise ValueError(f'installed distribution differs from validated base: {name}=={version}')
            result[name] = version
    if not INTERNAL.issubset(result):
        raise ValueError('not all five Suite distributions were installed')
    return result


def verify_selection_manifest(report: Path, owned: dict, external: dict, *, required: bool = False) -> dict | None:
    path = report.parent / 'dsl-wheelhouse-selection.json'
    if not path.is_file():
        if required:
            raise ValueError('missing required minimized DSL wheelhouse manifest')
        return None  # Backward-compatible P32 standalone use.
    data = json.loads(path.read_text(encoding='utf-8'))
    if data.get('schema_version') != 1 or data.get('base_environment_sha256') != sha256(report):
        raise ValueError('DSL wheel selection does not match validated base environment')
    actual_owned = {name: sha256(wheel) for name, (_, wheel) in owned.items()}
    if data.get('suite_wheels') != actual_owned:
        raise ValueError('DSL wheel selection suite hashes mismatch')
    selected = data.get('selected_external_wheels')
    if not isinstance(selected, dict) or set(selected) != set(external):
        raise ValueError('DSL wheel selection names mismatch')
    for name, (version, wheel) in external.items():
        if selected[name] != {'filename': wheel.name, 'sha256': sha256(wheel), 'version': version}:
            raise ValueError(f'DSL wheel selection hash/version mismatch: {name}')
    if not isinstance(data.get('removed_wheels'), int) or data['removed_wheels'] < 0:
        raise ValueError('invalid DSL wheelhouse reduction count')
    if data.get('source_wheels') != len(external) + data['removed_wheels']:
        raise ValueError('inconsistent DSL wheelhouse reduction counts')
    return data


def install(artifact: Path, venv_dir: Path, provenance: Path, *, require_selection: bool = False) -> dict:
    if venv_dir.exists() or provenance.exists():
        raise ValueError('refusing to reuse DSL runtime or overwrite provenance')
    versions, owned, external, report = validate_inputs(artifact)
    selection = verify_selection_manifest(report, owned, external, required=require_selection)
    if not venv_dir.parent.is_dir():
        raise ValueError('DSL runtime parent directory does not exist')
    # Record exactly which validated inputs were used (also useful in CI logs).
    inventory = {'suite_wheels': {name: sha256(path) for name, (_, path) in owned.items()},
                 'external_wheels': {name: sha256(path) for name, (_, path) in external.items()},
                 'base_environment_sha256': sha256(report)}
    if selection is not None:
        inventory['selection_manifest_sha256'] = sha256(report.parent / 'dsl-wheelhouse-selection.json')
    constraints = venv_dir.parent / (venv_dir.name + '-constraints.txt')
    if constraints.exists():
        raise ValueError(f'refusing to overwrite constraints: {constraints}')
    constraints.write_text(''.join(f'{name}=={version}\n' for name, version in sorted(versions.items())
                                   if name not in BOOTSTRAP), encoding='utf-8')
    try:
        venv.EnvBuilder(with_pip=True, system_site_packages=False).create(venv_dir)
        interpreter = venv_dir / ('Scripts/python.exe' if sys.platform == 'win32' else 'bin/python')
        external_dir = report.parent / 'wheelhouse'
        suite_files = [str(owned[name][1]) for name in sorted(owned)]
        subprocess.run([str(interpreter), '-I', '-m', 'pip', '--isolated', '--no-cache-dir', 'install',
                        '--no-index', '--only-binary=:all:', '--find-links', str(external_dir),
                        '--constraint', str(constraints), *suite_files], check=True)
        subprocess.run([str(interpreter), '-I', '-m', 'pip', '--isolated', 'check'], check=True)
        installed = json.loads(subprocess.check_output([str(interpreter), '-I', '-m', 'pip', '--isolated', 'inspect'], text=True))
        current = verify_installed(installed, versions)
        result = {'schema_version': 1, 'validated_runtime': report.relative_to(artifact).as_posix(),
                  'environment': inventory, 'installed': current, 'offline': True}
        provenance.write_text(json.dumps(result, indent=2, sort_keys=True) + '\n', encoding='utf-8')
        return result
    except BaseException:
        import shutil
        shutil.rmtree(venv_dir, ignore_errors=True)
        raise
    finally:
        constraints.unlink(missing_ok=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    parser.add_argument('--venv', type=Path, required=True)
    parser.add_argument('--provenance', type=Path, required=True)
    parser.add_argument('--require-selection', action='store_true',
                        help='Require validated P33 minimized wheelhouse selection manifest')
    args = parser.parse_args(argv)
    try:
        install(args.artifact.resolve(), args.venv.absolute(), args.provenance.absolute(),
                require_selection=args.require_selection)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f'[DSL] offline compiler installation failed: {exc}', file=sys.stderr)
        return 1
    print('[DSL] compiler installed offline from validated Suite wheelhouse')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
