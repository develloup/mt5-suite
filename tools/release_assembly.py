"""Verify draft RC installers and assemble compact, digest-pinned evidence."""
import argparse
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marketforge as mf
from artifact_archive import pack
from artifact_store import ReleaseArtifactStore
from release_lock import validate_lock, ASSET
from release_package_bundle import retrieve
from downstream_resume import prepare, recorder
from finalize_rc import EVIDENCE, validate_evidence
from artifact_store import fingerprint


def verify_runner(lock, runner):
    if runner not in (lock['build']['linux_runner'], lock['build']['windows_runner']):
        raise ValueError('Unknown runner')


def fetch(store, lock, runner, root):
    verify_runner(lock, runner)
    retrieve(store, f'marketforge-installers-{runner}', Path(root) / 'installer-input', store.assets())


def publish(store, lock, runner, root, record=None):
    verify_runner(lock, runner)
    source = Path(root) / 'installation-validation'
    report = mf.read(source / 'summary.json')
    if (report.get('success') is not True or report.get('version') != lock['version']
            or report.get('lock_digest') != mf.digest(lock)):
        raise ValueError('Invalid installation validation')
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / 'validation.zip'
        if record:
            record(f'marketforge-validation-{runner}', source)
        pack(source, archive)
        store.put(f'marketforge-validation-{runner}.zip', archive)


def assemble(store, lock, root):
    root = Path(root)
    store.check_release(write=True)
    assets = store.assets()
    if EVIDENCE in assets:
        row = assets[EVIDENCE]
        validate_evidence(store, lock, fingerprint(root / '.marketforge/lock.json'), row['digest'])
        return row
    names = mf.expected_cells(lock)
    index = {name: assets[name]['digest'] for name in
             [ASSET] + (['marketforge-dsl-runtime.zip'] if lock.get('dsl_sources') else []) + [n + '.zip' for n in names]}
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        tmp = Path(tmp)
        for name in names:
            retrieve(store, name, tmp / 'cells' / name, assets)
        if lock.get('dsl_sources'):
            retrieve(store, 'marketforge-dsl-runtime', tmp / 'runtime', assets)
            if (tmp / 'runtime/dsl-python-runtime.json').read_bytes() != (tmp / 'cells/marketforge-dsl/dsl-python-runtime.json').read_bytes():
                raise ValueError('DSL runtime evidence differs')
        evidence = tmp / 'evidence'
        mf.collect(lock, tmp / 'cells', evidence, copy_cells=False)
        if lock.get('promotion') and mf.read(evidence / 'python-dependencies.json') != lock['python_dependencies']:
            raise ValueError('Stable Python dependencies differ from promoted RC')
        mf.write(evidence / 'release-assets.json', index)
        # The compact checksum inventory also covers the release asset index.
        mf.write(evidence / 'SHA256SUMS.json', {p.name: mf.file_sha256(p)
                 for p in sorted(evidence.iterdir()) if p.is_file() and p.name != 'SHA256SUMS.json'})
        archive = tmp / 'evidence.zip'
        pack(evidence, archive)
        return store.put('marketforge-suite-evidence.zip', archive)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['fetch', 'publish', 'assemble'])
    args = parser.parse_args()
    store = ReleaseArtifactStore(os.environ['GITHUB_REPOSITORY'], int(os.environ['MF_RELEASE_ID']),
                                 os.environ['MF_VERSION'], os.environ['MF_COMMIT'])
    lock = validate_lock(Path('.marketforge/lock.json'), store)
    if args.command == 'assemble':
        result = assemble(store, lock, '.')
        with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
            stream.write(f"evidence_digest={result['digest']}\n")
    else:
        runner = os.environ['MF_RUNNER']
        if args.command == 'fetch':
            if not prepare(store, lock, 'verify', runner, '.'):
                fetch(store, lock, runner, '.')
        else:
            publish(store, lock, runner, '.', recorder(store, lock, 'verify', runner, '.'))


if __name__ == '__main__':
    main()
