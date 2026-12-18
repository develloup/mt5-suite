"""Record an explicitly accepted published RC without rebuilding any cell."""
import base64
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marketforge as mf
from artifact_store import ReleaseArtifactStore
from finalize_rc import EVIDENCE, validate_evidence, snapshot
from release_lock import ASSET, get_lock, validate_lock
from release_suite import GitHub, contents, stable_manifest, verify_rc_configuration


def record_receipt(api, repository, receipt):
    """Keep the accepted asset identity after temporary RC storage is removed."""
    branch = 'marketforge-candidates'
    path = 'approvals/' + receipt['version'] + '.json'
    candidate = contents(api, repository, 'candidates/' + receipt['version'] + '.json', branch)
    if mf.digest(candidate) != receipt['candidate_digest']:
        raise ValueError('Recorded candidate differs from approval receipt')
    previous = contents(api, repository, path, branch, missing=True)
    if previous is not None:
        if previous != receipt:
            raise ValueError('RC already has a different approval receipt')
        return
    encoded = base64.b64encode((json.dumps(receipt, sort_keys=True, indent=2) + '\n').encode()).decode()
    api.request(f'repos/{repository}/contents/{path}', {
        'branch': branch, 'message': 'Record approval of ' + receipt['version'],
        'content': encoded}, 'PUT')
    if contents(api, repository, path, branch) != receipt:
        raise ValueError('Approval receipt readback differs')


def approve(store, manifest, evidence_digest, *, record=mf.record_candidate):
    if not re.fullmatch(r'sha256:[0-9a-f]{64}', evidence_digest):
        raise ValueError('Explicit evidence SHA-256 required')
    if store.check_release().get('draft') is not False:
        raise ValueError('Approval requires a published pre-release')
    tag = store.api.request(f'repos/{store.repository}/git/ref/tags/{store.version}')
    if tag.get('object', {}).get('type') != 'commit' or tag.get('object', {}).get('sha') != store.commit:
        # GitHub creates lightweight release tags; do not silently accept other targets.
        raise ValueError('RC tag does not point to the Suite commit')
    rows = store.assets()
    if rows[EVIDENCE]['digest'] != evidence_digest:
        raise ValueError('Evidence differs from manually accepted digest')
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / 'lock.json'
        get_lock(store, path, rows[ASSET]['digest'])
        lock = validate_lock(path, store)
        verify_rc_configuration(manifest, manifest, lock)
        payload = {}

        def read_candidate(folder):
            payload['python_dependencies'] = mf.read(folder / 'python-dependencies.json')
            if 'inference_backends' in lock:
                payload['native_backend_provenance'] = mf.read(folder / 'native-backend-provenance.json')
            stable_manifest({**lock, **payload}, 'suite.json')

        before = validate_evidence(store, lock, rows[ASSET]['digest'], evidence_digest,
                                   published=True, evidence_reader=read_candidate)
        if store.check_release().get('draft') is not False or snapshot(store, before) != before:
            raise ValueError('Release changed during approval')
        record(lock, store.repository, payload['python_dependencies'], payload.get('native_backend_provenance'))
        return {'schema': 1, 'version': store.version, 'suite_commit': store.commit,
                'release_id': store.release_id, 'repository': store.repository,
                'evidence_digest': evidence_digest, 'lock_digest': rows[ASSET]['digest'],
                'candidate_digest': mf.digest({**lock, **payload})}


def main():
    if (os.environ['GITHUB_EVENT_NAME'] != 'workflow_dispatch'
            or os.environ['GITHUB_REF'] != 'refs/heads/' + os.environ['DEFAULT_BRANCH']
            or os.environ['MF_ACCEPTED'] != 'true'):
        raise ValueError('Explicit manual acceptance on the default branch required')
    sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    if sha != os.environ['GITHUB_SHA']:
        raise ValueError('Unexpected Suite checkout')
    manifest = mf.validate(mf.read(Path('suite.json')))
    store = ReleaseArtifactStore(os.environ['GITHUB_REPOSITORY'], int(os.environ['MF_RELEASE_ID']),
                                 manifest['version'], sha)
    receipt = approve(store, manifest, os.environ['MF_EVIDENCE_DIGEST'])
    record_receipt(GitHub(), store.repository, receipt)
    print(f'Approved {store.version}, release {store.release_id}, evidence {os.environ["MF_EVIDENCE_DIGEST"]}')


if __name__ == '__main__':
    main()
