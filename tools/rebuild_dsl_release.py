#!/usr/bin/env python3
"""Rebuild the published DSL release from locked checkouts and compare bytes.

This command never downloads sources or dependencies.  Use the P32/P33 offline
installer first and execute it with the resulting DSL Python interpreter.
The SHA-256 evidence is an integrity check, not a producer signature.
"""
from __future__ import annotations

import argparse
import importlib.metadata
from pathlib import Path
import re
import sys

# Support python -I exactly like other Suite release tools.
sys.path.insert(0, str(Path(__file__).resolve().parent))

import dsl_build_attestation as attestation
import marketforge as mf
from run_dsl_release import execute as build_release


BOOTSTRAP = frozenset({'pip', 'setuptools', 'wheel'})


def installed_distributions() -> dict[str, str]:
    """Return the environment actually running this verifier/compiler."""
    result = {}
    for distribution in importlib.metadata.distributions():
        name = distribution.metadata.get('Name')
        if not name:
            raise ValueError('installed distribution without a name')
        key = re.sub(r'[-_.]+', '-', name).lower()
        if key in result:
            raise ValueError(f'duplicate installed distribution: {key}')
        result[key] = distribution.version
    return {name: version for name, version in result.items() if name not in BOOTSTRAP}


def verify_environment(runtime_path: Path) -> None:
    """Reject a rebuild with different interpreter-site packages."""
    expected = attestation._runtime(attestation.load(runtime_path))['installed']
    actual = installed_distributions()
    if actual != expected:
        missing = sorted(set(expected) - set(actual))
        extra = sorted(set(actual) - set(expected))
        changed = sorted(name for name in set(actual) & set(expected) if actual[name] != expected[name])
        raise ValueError(f'DSL rebuild environment differs from published runtime: '
                         f'missing={missing}, extra={extra}, versions={changed}')


def rebuild(lock_path: Path, published_archive: Path, published_runtime: Path,
            published_attestation: Path, checkout_root: Path, output: Path, *,
            environment_check: bool = True) -> dict:
    """Verify published inputs, rebuild, then compare output bytes and attestations."""
    lock = mf.validate(mf.read(lock_path), locked=True)
    expected_digest = mf.digest(lock)
    # The published attestation must match authoritative lock and both assets.
    original = attestation.verify(lock, expected_digest, published_archive,
                                  published_runtime, published_attestation)
    if environment_check:
        verify_environment(published_runtime)
    if output.exists():
        raise ValueError(f'DSL rebuild output already exists: {output}')

    # Builds through the same P30 pipeline, including commit checks, P27/P28
    # parity, ZIP validation and an independently recreated P34 attestation.
    build_release(lock_path, output, checkout_root, published_runtime)
    rebuilt_zip = output / f"marketforge-{lock['version']}-dsl-configurations.zip"
    rebuilt_runtime = output / 'dsl-python-runtime.json'
    rebuilt_attestation = output / 'dsl-build-attestation.json'
    reproduced = attestation.verify(lock, expected_digest, rebuilt_zip,
                                    rebuilt_runtime, rebuilt_attestation)
    if original != reproduced:
        fields = sorted(key for key in set(original) | set(reproduced)
                        if original.get(key) != reproduced.get(key))
        raise ValueError('DSL rebuilt attestation differs: ' + ', '.join(fields))
    # ZIP equality is deliberately checked separately: the attestation is not
    # a substitute for byte-identical release artifacts.
    if attestation.sha(rebuilt_zip) != attestation.sha(published_archive):
        raise ValueError('DSL rebuilt ZIP is not byte-for-byte identical')
    if attestation.sha(rebuilt_runtime) != attestation.sha(published_runtime):
        raise ValueError('DSL rebuilt runtime provenance differs')
    if attestation.sha(rebuilt_attestation) != attestation.sha(published_attestation):
        raise ValueError('DSL rebuilt attestation bytes differ')
    return {'version': lock['version'], 'lock_digest': expected_digest,
            'archive_sha256': original['archive_sha256'],
            'configuration_count': original['configuration_count']}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock', type=Path, required=True)
    parser.add_argument('--published-archive', type=Path, required=True)
    parser.add_argument('--published-runtime', type=Path, required=True)
    parser.add_argument('--published-attestation', type=Path, required=True)
    parser.add_argument('--checkout-root', type=Path, default=Path('.'))
    parser.add_argument('--output-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        result = rebuild(args.lock, args.published_archive, args.published_runtime,
                         args.published_attestation, args.checkout_root, args.output_dir)
    except (ValueError, OSError) as exc:
        print(f'[DSL] reproducibility check failed: {exc}', file=sys.stderr)
        return 1
    print(f"[DSL] reproducible release OK: {result['version']}, "
          f"{result['configuration_count']} YAML configurations, sha256={result['archive_sha256']}")
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
