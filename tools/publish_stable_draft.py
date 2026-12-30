"""Validate the stable build store, publish consumer assets, then retire managed RCs."""
import os
import re
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marketforge as mf
import release_suite as rs
import release_notes as notes
from artifact_store import ReleaseArtifactStore, RC, SHA
from release_lock import get_lock, validate_lock
from finalize_rc import EVIDENCE, validate_evidence
from release_diagnostics import remove_diagnostics
from release_package_bundle import retrieve


def cleanup(api, repository, lock, release, *, include_drafts=False):
    if release.get('draft') is not False or release.get('tag_name') != lock['version']:
        raise ValueError('Stable publication not confirmed')
    rs.verify_published(api, repository, release, lock)
    if rs.peel_tag(api, repository, lock['version']) != lock['suite_commit']:
        raise ValueError('Stable tag mismatch')
    receipt = rs.contents(api, repository, 'releases/'+lock['version']+'.json', lock['suite_commit'])
    candidate = receipt['candidate']
    if candidate['version'] != lock['promotion']['candidate'] or rs.stable_manifest(candidate, lock['promotion']['manifest'], lock['promotion'].get('tooling_commit')) != {k:v for k,v in lock.items() if k != 'suite_commit'}:
        raise ValueError('Promotion receipt mismatch')
    page = 1
    targets = []
    while True:
        rows = api.get(f'repos/{repository}/releases?per_page=100&page={page}')
        for row in rows:
            version = row['tag_name']
            if not RC.fullmatch(version) or version.split('-rc')[0] != lock['version'] or row.get('prerelease') is not True:
                continue
            if row.get('draft') is True and include_drafts:
                commit = row.get('target_commitish')
                if not isinstance(commit, str) or not SHA.fullmatch(commit) or rs.peel_tag(api, repository, version) is not None:
                    continue
            elif row.get('draft') is False:
                commit = rs.peel_tag(api, repository, version)
            else:
                continue
            if commit and row.get('body') == ReleaseArtifactStore(repository, row['id'], version, commit).marker and row.get('target_commitish') == commit:
                targets.append(row)
        if len(rows) < 100:break
        page += 1
    for row in targets:
        endpoint = f'repos/{repository}/releases/{row["id"]}'
        current = api.get(endpoint)
        fields = ('id', 'tag_name', 'draft', 'prerelease', 'body', 'target_commitish')
        if any(current.get(key) != row.get(key) for key in fields):
            raise ValueError('RC changed before cleanup')
        expected_tag = None if row['draft'] else row['target_commitish']
        if rs.peel_tag(api, repository, row['tag_name']) != expected_tag:
            raise ValueError('RC tag changed before cleanup')
        api.request(endpoint, method='DELETE')


def verify_recovery_baseline(api, repository, lock, candidate, manifest_path):
    # The current checkout provides publication tooling only, never new build
    # inputs. The original candidate, approval and promoted recipe must agree.
    promotion = lock['promotion']
    if (promotion['manifest'] != manifest_path or
            not re.fullmatch(r'[A-Za-z0-9_./-]+', manifest_path) or
            Path(manifest_path).is_absolute() or '..' in Path(manifest_path).parts):
        raise ValueError('Recovery requires the original manifest path')
    current = mf.read(Path(manifest_path))
    original = rs.contents(api, repository, manifest_path, candidate['suite_commit'])
    rs.verify_rc_configuration(current, original, candidate)
    approval = rs.contents(api, repository, 'approvals/'+candidate['version']+'.json', 'marketforge-candidates')
    if (approval.get('schema') != 1 or approval.get('repository') != repository or
            approval.get('version') != candidate['version'] or
            approval.get('suite_commit') != candidate['suite_commit'] or
            approval.get('candidate_digest') != mf.digest(candidate)):
        raise ValueError('Recovery requires the matching RC approval receipt')
    expected = rs.stable_manifest(candidate, manifest_path, promotion.get('tooling_commit'))
    stored = rs.contents(api, repository, manifest_path, lock['suite_commit'])
    receipt = rs.contents(api, repository, 'releases/'+lock['version']+'.json', lock['suite_commit'])
    expected_receipt = {'version': lock['version'], 'candidate': candidate}
    if promotion.get('tooling_commit') is not None:
        expected_receipt['tooling_commit'] = promotion['tooling_commit']
    if (expected != {k:v for k,v in lock.items() if k != 'suite_commit'} or
            stored != expected or receipt != expected_receipt):
        raise ValueError('Recovery draft differs from its pinned promotion recipe')


def publish_existing(api, repository, release_id, lock_digest, evidence_digest, manifest_path):
    if (type(release_id) is not int or release_id <= 0 or
            not all(re.fullmatch(r'sha256:[0-9a-f]{64}', digest)
                    for digest in (lock_digest, evidence_digest))):
        raise ValueError('Explicit stable draft ID, lock digest and evidence digest required')
    row = api.get(f'repos/{repository}/releases/{release_id}')
    if (row.get('id') != release_id or row.get('draft') is not True or
            row.get('prerelease') is not False or
            mf.versions(row['tag_name'])['prerelease']):
        raise ValueError('Recovery requires an unpublished stable draft')
    store = ReleaseArtifactStore(repository, release_id, row['tag_name'], row['target_commitish'])
    publish(store, lock_digest, api, recovery_manifest=manifest_path,
            evidence_digest=evidence_digest)


def publish(store, lock_digest, api, *, recovery_manifest=None, evidence_digest=None):
    with tempfile.TemporaryDirectory() as directory:
        root = Path(directory)
        path = root/'lock.json'
        get_lock(store, path, lock_digest)
        lock = validate_lock(path, store)
        candidate = rs.contents(api, store.repository, 'candidates/'+lock['promotion']['candidate']+'.json', 'marketforge-candidates')
        if recovery_manifest is not None:
            verify_recovery_baseline(api, store.repository, lock, candidate, recovery_manifest)
        rows = store.assets()
        before = validate_evidence(store, lock, lock_digest,
                                   evidence_digest if evidence_digest is not None else rows[EVIDENCE]['digest'])
        cells = root/'cells'
        for name in mf.expected_cells(lock):
            retrieve(store, name, cells/name, rows)
        bundle = root/'bundle'
        mf.collect(lock, cells, bundle)
        rs.verify_build(candidate, lock, bundle)
        output = root/'release-assets'
        rs.stage_assets(lock, bundle, output)
        if lock.get("dsl_sources"):
            raise ValueError("Private DSL releases cannot be published with current tooling")
        notes.generate(api, rs.GitHub(os.environ.get('MF_SOURCE_TOKEN')), store.repository, lock, candidate, bundle, output)
        remove_diagnostics(store)
        rs.publish(api, store.repository, lock, output, (output/'RELEASE_NOTES.md').read_text(encoding='utf-8'), build_store=store, build_snapshot=before)
        cleanup(api, store.repository, lock, api.get(store.endpoint),
                include_drafts=os.environ.get('MF_CLEANUP_RC_DRAFTS') == 'true')


if __name__ == '__main__':
    if sys.argv[1:] == ['--publish-existing']:
        if (os.environ['GITHUB_EVENT_NAME'] != 'workflow_dispatch' or
                os.environ['GITHUB_REF'] != 'refs/heads/'+os.environ['DEFAULT_BRANCH']):
            raise ValueError('Explicit recovery on the default branch required')
        publish_existing(rs.GitHub(), os.environ['GITHUB_REPOSITORY'],
                         int(os.environ['MF_RELEASE_ID']), os.environ['MF_LOCK_ASSET_DIGEST'],
                         os.environ['MF_EVIDENCE_DIGEST'], os.environ['MF_MANIFEST'])
        sys.exit(0)
    if sys.argv[1:] == ['--cleanup-only']:
        lock = mf.validate(mf.read(Path('.marketforge/lock.json')), locked=True)
        repository = os.environ['GITHUB_REPOSITORY']
        api = rs.GitHub()
        cleanup(api, repository, lock, api.get(f"repos/{repository}/releases/tags/{lock['version']}"),
                include_drafts=os.environ.get('MF_CLEANUP_RC_DRAFTS') == 'true')
        sys.exit(0)
    publish(ReleaseArtifactStore(os.environ['GITHUB_REPOSITORY'], int(os.environ['MF_RELEASE_ID']), os.environ['MF_VERSION'], os.environ['MF_COMMIT']), os.environ['MF_LOCK_ASSET_DIGEST'], rs.GitHub())
