#!/usr/bin/env python3
"""P33: prune validated Python base wheels to the exact offline DSL dependency closure.

Resolution uses pip against only validated local wheels and all base-runtime
version pins.  No wheel is removed until the entire dry-run plan is checked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import unquote, urlsplit

# -I excludes the script directory from sys.path: load the sibling tool explicitly.
import importlib.util
_spec = importlib.util.spec_from_file_location('dsl_offline_runtime', Path(__file__).with_name('install_dsl_runtime.py'))
_runtime = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_runtime)
BOOTSTRAP = _runtime.BOOTSTRAP
INTERNAL = _runtime.INTERNAL
normalize = _runtime.normalize
sha256 = _runtime.sha256
validate_inputs = _runtime.validate_inputs

MANIFEST = 'dsl-wheelhouse-selection.json'


def selected_from_report(
    plan: dict, owned: dict, external: dict, versions: dict[str, str]
) -> set[str]:
    rows = plan.get('install')
    if not isinstance(rows, list) or not rows:
        raise ValueError('pip dry-run plan lacks installed packages')
    selected: set[str] = set()
    seen: set[str] = set()
    for row in rows:
        metadata = row.get('metadata') if isinstance(row, dict) else None
        source = row.get('download_info') if isinstance(row, dict) else None
        if not isinstance(metadata, dict) or not isinstance(source, dict):
            raise ValueError('malformed pip dry-run entry')
        raw_name, version, url = metadata.get('name'), metadata.get('version'), source.get('url')
        if not all(isinstance(x, str) and x for x in (raw_name, version, url)):
            raise ValueError('pip dry-run entry is missing name, version, or source URL')
        name = normalize(raw_name)
        if name in seen:
            raise ValueError(f'duplicate planned distribution: {name}')
        seen.add(name)
        if versions.get(name) != version:
            raise ValueError(f'pip chose a nonvalidated distribution: {name}=={version}')
        parsed = urlsplit(url)
        if parsed.scheme != 'file' or parsed.netloc not in ('', 'localhost'):
            raise ValueError(f'pip attempted a nonlocal distribution: {name}')
        from urllib.request import url2pathname
        chosen = Path(url2pathname(unquote(parsed.path))).resolve(strict=True)
        group = owned if name in INTERNAL else external
        if name not in group or group[name][0] != version or chosen != group[name][1].resolve(strict=True):
            raise ValueError(f'pip chose a wheel outside the validated input: {name}')
        if name not in INTERNAL:
            selected.add(name)
    if not INTERNAL.issubset(seen):
        raise ValueError(f'pip plan missing Suite wheels: {sorted(INTERNAL - seen)}')
    return selected


def reduce_wheelhouse(artifact: Path, *, python: str = sys.executable) -> dict:
    artifact = artifact.resolve()
    versions, owned, external, report = validate_inputs(artifact)
    selection = report.parent / MANIFEST
    if selection.exists():
        raise ValueError(f'already reduced; refusing to overwrite {selection}')
    wheelhouse = report.parent / 'wheelhouse'
    # A local constraints file avoids any dependency drift in the dry run.
    with tempfile.TemporaryDirectory(prefix='dsl-wheel-plan-') as work:
        workdir = Path(work)
        constraints = workdir / 'versions.txt'
        constraints.write_text(''.join(f'{n}=={v}\n' for n, v in sorted(versions.items())
                                       if n not in BOOTSTRAP), encoding='utf-8')
        plan_path = workdir / 'pip-plan.json'
        cmd = [python, '-I', '-m', 'pip', '--isolated', '--no-cache-dir', 'install',
               '--dry-run', '--ignore-installed', '--no-index', '--only-binary=:all:',
               '--find-links', str(wheelhouse), '--constraint', str(constraints),
               '--report', str(plan_path),
               *(str(owned[n][1]) for n in sorted(owned))]
        subprocess.run(cmd, check=True)
        chosen = selected_from_report(json.loads(plan_path.read_text(encoding='utf-8')),
                                      owned, external, versions)
    kept = {name: {'filename': path.name, 'sha256': sha256(path), 'version': version}
            for name, (version, path) in sorted(external.items()) if name in chosen}
    removed = [path for name, (_, path) in external.items() if name not in chosen]
    metadata = {
        'schema_version': 1,
        'base_environment_sha256': sha256(report),
        'suite_wheels': {name: sha256(path) for name, (_, path) in sorted(owned.items())},
        'selected_external_wheels': kept,
        'source_wheels': len(external),
        'removed_wheels': len(removed),
    }
    # Prepare the manifest atomically before modifying the wheelhouse. The
    # installer refuses mismatched/stale selections if a later removal fails.
    candidate = selection.with_name(selection.name + '.tmp')
    if candidate.exists():
        raise ValueError(f'temporary selection manifest already exists: {candidate}')
    try:
        candidate.write_text(json.dumps(metadata, sort_keys=True, indent=2) + '\n', encoding='utf-8')
        os.replace(candidate, selection)
        for path in removed:
            path.unlink()
    finally:
        candidate.unlink(missing_ok=True)
    print(f'[DSL] wheelhouse minimized: {len(external)} -> {len(kept)} external wheels', flush=True)
    return metadata


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        reduce_wheelhouse(args.artifact)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f'[DSL] wheelhouse minimization failed: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
