"""Publish a complete, digest-pinned RC only after successful assembly."""
import os
from pathlib import Path
import re
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marketforge as mf
from artifact_archive import unpack
from artifact_store import ReleaseArtifactStore, diagnostic_asset
from release_diagnostics import remove_diagnostics
from release_lock import ASSET, validate_lock

EVIDENCE = 'marketforge-suite-evidence.zip'


def snapshot(store, expected, *, draft_diagnostics=False):
    rows = store.assets()
    if draft_diagnostics:
        rows = {name: row for name, row in rows.items() if not diagnostic_asset(name)}
    if set(rows) != set(expected):
        raise ValueError('Unexpected or missing release assets: ' + str(sorted(set(rows) ^ set(expected))))
    result = {}
    for name, row in rows.items():
        digest = row.get('digest', '')
        if not isinstance(digest, str) or not re.fullmatch(r'sha256:[0-9a-f]{64}', digest) or type(row.get('size')) is not int or row['size'] <= 0:
            raise ValueError('Invalid asset metadata: ' + name)
        store.verify_metadata(row, name, row['size'], digest)
        result[name] = (row['id'], row['size'], digest)
    return result


def validate_evidence(store, lock, lock_digest, evidence_digest, *, published=False, evidence_reader=None):
    release = store.check_release(write=not published)
    if published and release.get("draft") is not False:
        raise ValueError("Approval requires a published pre-release")
    cells = mf.expected_cells(lock)
    expected = [ASSET] + (['marketforge-dsl-runtime.zip'] if lock.get('dsl_sources') else []) + [name + '.zip' for name in cells]
    before = snapshot(store, expected + [EVIDENCE], draft_diagnostics=not published)
    if before[ASSET][2] != lock_digest or before[EVIDENCE][2] != evidence_digest:
        raise ValueError('Workflow digest mismatch')
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        store.get(EVIDENCE, tmp / 'evidence.zip', evidence_digest)
        folder = tmp / 'evidence'
        unpack(tmp / 'evidence.zip', folder)
        if mf.read(folder / 'suite.lock.json') != lock:
            raise ValueError('Evidence lock mismatch')
        summary = mf.read(folder / 'summary.json')
        if (summary.get('success') is not True or summary.get('version') != lock['version']
                or summary.get('lock_digest') != mf.digest(lock) or summary.get('cells') != cells):
            raise ValueError('Incomplete assembly evidence')
        test_contract = mf.component_tests
        if test_contract.enabled(lock):
            test_contract.verify_compact(lock, mf.read(folder / 'component-tests.json'), cells)
        if mf.read(folder / 'release-assets.json') != {name: before[name][2] for name in expected}:
            raise ValueError('Asset index mismatch')
        checksums = {p.relative_to(folder).as_posix(): mf.file_sha256(p)
                     for p in folder.rglob('*') if p.is_file() and p.name != 'SHA256SUMS.json'}
        if mf.read(folder / 'SHA256SUMS.json') != checksums:
            raise ValueError('Evidence checksum mismatch')
        if evidence_reader is not None:
            evidence_reader(folder)
    if snapshot(store, expected + [EVIDENCE], draft_diagnostics=not published) != before:
        raise ValueError('Assets changed during finalization')
    return before


def finalize(store, lock, lock_digest, evidence_digest):
    if lock.get("dsl_sources"):
        raise ValueError("Private DSL candidate cannot be published")
    if not mf.versions(lock['version'])['prerelease']:
        raise ValueError('Stable builds require stable publication')
    before = validate_evidence(store, lock, lock_digest, evidence_digest)
    store.check_release(write=True)
    remove_diagnostics(store)
    if snapshot(store, before) != before:
        raise ValueError('Assets changed before publication')
    store.api.request(store.endpoint, 'PATCH', {'draft': False, 'prerelease': True, 'make_latest': 'false'})
    if store.check_release().get('draft') is not False:
        raise ValueError('Release publication not confirmed')


def main():
    store = ReleaseArtifactStore(os.environ['GITHUB_REPOSITORY'], int(os.environ['MF_RELEASE_ID']),
                                 os.environ['MF_VERSION'], os.environ['MF_COMMIT'])
    lock = validate_lock(Path('.marketforge/lock.json'), store)
    finalize(store, lock, os.environ['MF_LOCK_ASSET_DIGEST'], os.environ['MF_EVIDENCE_DIGEST'])


if __name__ == '__main__':
    main()
