#!/usr/bin/env python3
"""Bind RC recording to an explicitly approved successful trial run."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marketforge as mf


def validate_run(run, repository, branch, sha, run_id):
    if (run.get('id') != int(run_id) or run.get('status') != 'completed'
            or run.get('conclusion') != 'success'
            or run.get('event') != 'workflow_dispatch'
            or run.get('path') != '.github/workflows/build-suite.yml'
            or run.get('repository', {}).get('full_name', '').lower() != repository.lower()
            or run.get('head_branch') != branch or run.get('head_sha') != sha):
        raise ValueError('Approved run must be a successful manual Build Suite on the same default-branch commit')


def fetch(output):
    run_id = os.environ.get('APPROVED_RUN_ID', '')
    if not re.fullmatch(r'[1-9][0-9]*', run_id):
        raise ValueError('record_candidate requires a positive approved_run_id')
    repository = os.environ['GITHUB_REPOSITORY']
    branch = os.environ['DEFAULT_BRANCH']
    if os.environ.get('GITHUB_REF') != 'refs/heads/' + branch:
        raise ValueError('Record candidates only from the default branch')
    sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], text=True).strip()
    run = json.loads(subprocess.check_output(['gh', 'api', f'repos/{repository}/actions/runs/{run_id}'], text=True))
    validate_run(run, repository, branch, sha, run_id)
    subprocess.run(['gh', 'run', 'download', run_id, '--repo', repository,
                    '--name', 'marketforge-trial-approval', '--dir', str(output)], check=True)


def compare(approved, lock_path, bundle=None):
    lock = mf.validate(mf.read(lock_path), locked=True)
    if not mf.versions(lock['version'])['prerelease']:
        raise ValueError('Only RC versions can be recorded')
    if mf.read(approved / 'suite.lock.json') != lock:
        raise ValueError('Source lock differs from approved trial; qualify again')
    summary = mf.read(approved / 'summary.json')
    if (summary.get('success') is not True or summary.get('version') != lock['version']
            or summary.get('lock_digest') != mf.digest(lock)):
        raise ValueError('Invalid approved trial summary')
    if bundle is not None:
        names = ['python-dependencies.json']
        if 'inference_backends' in lock:
            names.append('native-backend-provenance.json')
        for name in names:
            if mf.read(approved / name) != mf.read(bundle / name):
                raise ValueError(f'{name} differs from approved trial; qualify again')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='command', required=True)
    get = sub.add_parser('fetch')
    get.add_argument('--output', type=Path, required=True)
    check = sub.add_parser('compare')
    check.add_argument('--approved', type=Path, required=True)
    check.add_argument('--lock', type=Path, required=True)
    check.add_argument('--bundle', type=Path)
    args = parser.parse_args()
    if args.command == 'fetch':
        fetch(args.output)
    else:
        compare(args.approved, args.lock, args.bundle)


if __name__ == '__main__':
    main()
