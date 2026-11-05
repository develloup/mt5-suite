#!/usr/bin/env python3
"""Run the locked P29 DSL gate and package its generated release configurations."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

# -I intentionally excludes the script directory from sys.path. These are
# trusted sibling release tools from the same pinned Suite checkout.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import marketforge as mf
from package_dsl_release import package_release, verify_archive
from validate_dsl_release import release_gate
from dsl_build_attestation import create as create_attestation, verify as verify_attestation


def locked_checkout(lock: dict, name: str, root: Path) -> Path:
    entry = lock['dsl_sources'][name]
    path = (root / entry['path']).resolve()
    if not path.is_relative_to(root.resolve()) or not path.is_dir():
        raise ValueError(f"missing or unsafe DSL checkout: {name}: {path}")
    actual = subprocess.check_output(['git', '-C', str(path), 'rev-parse', 'HEAD'], text=True).strip()
    if actual != entry['commit']:
        raise ValueError(f"DSL checkout is not pinned to suite lock: {name}: {actual} != {entry['commit']}")
    return path


def execute(lock_path: Path, output: Path, checkout_root: Path, runtime_provenance: Path) -> dict:
    lock = mf.validate(mf.read(lock_path), locked=True)
    if not runtime_provenance.is_file():
        raise ValueError(f'missing DSL runtime provenance: {runtime_provenance}')
    if output.exists():
        raise ValueError(f"DSL artifact directory already exists: {output}")
    models = locked_checkout(lock, 'models', checkout_root)
    orchestrations = locked_checkout(lock, 'orchestrations', checkout_root)
    output.mkdir(parents=True)
    try:
        stage = output / 'staged'
        release_gate(models, orchestrations, stage)
        archive = output / f"marketforge-{lock['version']}-dsl-configurations.zip"
        sha = package_release(stage, archive)
        verified = verify_archive(archive)
        if verified["sha256"] != sha:
            raise ValueError("DSL archive hash changed after packaging")
        shutil.copy2(runtime_provenance, output / 'dsl-python-runtime.json')
        attestation = create_attestation(lock, mf.digest(lock), archive, output / 'dsl-python-runtime.json')
        mf.write(output / 'dsl-build-attestation.json', attestation)
        verify_attestation(lock, mf.digest(lock), archive, output / 'dsl-python-runtime.json',
                           output / 'dsl-build-attestation.json')
        report = {'success': True, 'version': lock['version'], 'lock_digest': mf.digest(lock)}
        mf.write(output / 'summary.json', {**report, 'sha256': sha, 'configuration_count': 32})
        mf.write(output / 'marketforge-versions.json', report)
        shutil.rmtree(stage)
        return report
    except BaseException:
        shutil.rmtree(output)
        raise


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock', type=Path, default=Path('.marketforge/lock.json'))
    parser.add_argument('--checkout-root', type=Path, default=Path('.'))
    parser.add_argument('--output-dir', type=Path, default=Path('dsl-release'))
    parser.add_argument('--runtime-provenance', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        report = execute(args.lock, args.output_dir, args.checkout_root, args.runtime_provenance)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f'[DSL] locked release failed: {exc}', file=sys.stderr)
        return 1
    print(f"[DSL] locked release OK: {report['version']}, 32 YAML configurations")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
