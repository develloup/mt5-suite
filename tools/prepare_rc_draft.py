#!/usr/bin/env python3
"""Prepare a draft without starting any build (migration stage P13a)."""
import os
from pathlib import Path
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marketforge as mf
from artifact_store import ReleaseArtifactStore, RC, SHA


def prepare(env, root, create=ReleaseArtifactStore.create, head=None, resume=ReleaseArtifactStore.resume_baseline):
    if (env.get('GITHUB_EVENT_NAME') != 'workflow_dispatch'
            or not env.get('MF_DEFAULT_BRANCH')
            or env.get('GITHUB_REF') != 'refs/heads/' + env['MF_DEFAULT_BRANCH']):
        raise ValueError('Draft preparation requires a manual default-branch run')
    if env.get('MF_RECORD_CANDIDATE') != 'false':
        raise ValueError('Draft preparation cannot record a candidate')
    root = Path(root).resolve()
    manifest = (root / env.get('MF_MANIFEST', 'suite.json')).resolve()
    if not manifest.is_relative_to(root):
        raise ValueError('Manifest must be inside Suite checkout')
    version = mf.validate(mf.read(manifest))['version']
    commit = env.get('GITHUB_SHA', '')
    if not RC.fullmatch(version) or not SHA.fullmatch(commit):
        raise ValueError('Expected RC manifest and pinned Suite commit')
    if head is None:
        head = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=root, text=True).strip()
    if head != commit:
        raise ValueError('Suite checkout does not match workflow commit')
    release_id = env.get('MF_RESUME_RELEASE_ID', '')
    if release_id:
        if not release_id.isascii() or not release_id.isdecimal() or int(release_id) <= 0:
            raise ValueError('Expected positive resume release ID')
        return resume(env['GITHUB_REPOSITORY'], int(release_id), version, commit).release_id
    return create(env['GITHUB_REPOSITORY'], version, commit).release_id


def main():
    release_id = prepare(os.environ, Path.cwd())
    with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
        stream.write(f'release_id={release_id}\n')
        stream.write(f"version={mf.read(Path(os.environ.get('MF_MANIFEST', 'suite.json')))['version']}\n")
    print(f'Prepared draft {release_id}; baseline preparation follows; no compilation started.')


if __name__ == '__main__':
    main()
