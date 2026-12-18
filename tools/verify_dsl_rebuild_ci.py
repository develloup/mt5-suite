#!/usr/bin/env python3
"""P36: validate published DSL assets and the retained offline wheelhouse.

The wheelhouse is obtained from an explicitly selected successful GitHub Actions
run.  Its wheel bytes must match the *published* P34 runtime attestation before
anything is installed.  No network access is performed by this tool.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys

# Python -I excludes the directory containing the script from sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import dsl_build_attestation as attestation
import install_dsl_runtime as runtime
import marketforge as mf


def _published_path(directory: Path, version: str, suffix: str) -> Path:
    return directory / f'marketforge-{version}-{suffix}'


def validate_release(lock_path: Path, published_dir: Path, tag: str, checkout_sha: str,
                     run_metadata_path: Path, repository: str) -> tuple[dict, dict]:
    lock = mf.validate(mf.read(lock_path), locked=True)
    if mf.versions(lock['version'])['prerelease'] or tag != lock['version']:
        raise ValueError('requested release tag differs from stable Suite lock')
    if checkout_sha != lock['suite_commit']:
        raise ValueError('checked-out release tag differs from pinned Suite commit')
    if not mf.REPO.fullmatch(repository):
        raise ValueError('invalid GitHub repository identity')
    if run_metadata_path is not None:
        run = json.loads(run_metadata_path.read_text(encoding='utf-8'))
        if not isinstance(run, dict) or run.get('conclusion') != 'success' or run.get('status') != 'completed':
            raise ValueError('selected GitHub Actions run was not successful and complete')
        repo = run.get('repository')
        if not isinstance(repo, dict) or repo.get('full_name', '').lower() != repository.lower():
            raise ValueError('selected Actions run belongs to a different repository')
        if run.get('name') not in {'Build Suite', 'Release Suite'}:
            raise ValueError('selected Actions run is not a Suite build/release workflow')
        if not isinstance(run.get('id'), int) or run['id'] <= 0:
            raise ValueError('invalid build run ID')
    # The source run may be a release promotion started on an RC tooling commit;
    # its retained wheels are authoritative only if EVERY wheel hash matches the
    # P34 provenance.  No matching-by-version shortcut is permitted.
    archive = _published_path(published_dir, tag, 'dsl-configurations.zip')
    provenance = _published_path(published_dir, tag, 'dsl-python-runtime.json')
    evidence = _published_path(published_dir, tag, 'dsl-build-attestation.json')
    verified = attestation.verify(lock, mf.digest(lock), archive, provenance, evidence)
    return lock, verified


def verify_wheelhouse(artifact: Path, published_runtime: Path) -> None:
    published = attestation._runtime(attestation.load(published_runtime))
    _, owned, external, report = runtime.validate_inputs(artifact)
    runtime.verify_selection_manifest(report, owned, external, required=True)
    actual = {
        'suite_wheels': {name: runtime.sha256(path) for name, (_, path) in owned.items()},
        'external_wheels': {name: runtime.sha256(path) for name, (_, path) in external.items()},
        'base_environment_sha256': runtime.sha256(report),
        'wheel_selection_sha256': runtime.sha256(report.parent / 'dsl-wheelhouse-selection.json'),
    }
    for field, values in actual.items():
        if values != published[field]:
            raise ValueError(f'GitHub Actions wheelhouse differs from published runtime: {field}')


def github_outputs(lock: dict, destination: Path) -> None:
    """Only emit validated lock-derived checkout values, never shell code."""
    with destination.open('a', encoding='utf-8') as stream:
        for key in ('common_py', 'models_py', 'pipeline_py', 'research_py', 'orchestrator_py'):
            item = lock['components'][key]
            for field in ('repository', 'path'):
                stream.write(f'{key}_{field}={item[field]}\n')
            stream.write(f'{key}_ref={item["commit"]}\n')
        for key in ('models', 'orchestrations'):
            item = lock['dsl_sources'][key]
            for field in ('repository', 'path'):
                stream.write(f'dsl_{key}_{field}={item[field]}\n')
            stream.write(f'dsl_{key}_ref={item["commit"]}\n')
        build = lock['build']
        stream.write(f'wheelhouse_artifact=marketforge-python-{build["linux_runner"]}-{build["tool_python"]}-base\n')


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock', type=Path, required=True)
    parser.add_argument('--release-dir', type=Path, required=True)
    parser.add_argument('--release-tag', required=True)
    parser.add_argument('--checkout-sha', required=True)
    parser.add_argument('--run-metadata', type=Path)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--wheelhouse', type=Path)
    parser.add_argument('--github-output', type=Path)
    args = parser.parse_args(argv)
    try:
        lock, _ = validate_release(args.lock, args.release_dir, args.release_tag,
                                   args.checkout_sha, args.run_metadata, args.repository)
        if args.wheelhouse is not None:
            verify_wheelhouse(args.wheelhouse, _published_path(args.release_dir, args.release_tag,
                                                               'dsl-python-runtime.json'))
        if args.github_output is not None:
            github_outputs(lock, args.github_output)
    except (ValueError, OSError, KeyError, TypeError, json.JSONDecodeError) as exc:
        print(f'[DSL] P36 CI preflight failed: {exc}', file=sys.stderr)
        return 1
    print(f'[DSL] P36 CI inputs verified: {args.release_tag}' +
          (', offline wheelhouse verified' if args.wheelhouse is not None else ''))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
