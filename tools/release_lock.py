#!/usr/bin/env python3
"""Transfer the frozen baseline using an explicitly identified RC release."""
import argparse
import os
from pathlib import Path
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marketforge as mf
from artifact_store import ReleaseArtifactStore, diagnostic_asset

ASSET = 'marketforge-suite-lock.json'


def validate_lock(path, store, *, require_dukascopy=True):
    lock = mf.validate(mf.read(path), locked=True)
    mf.dukascopy_record(lock,required=require_dukascopy)
    if (lock['version'], lock['suite_commit']) != (store.version, store.commit):
        raise ValueError('Lock does not match release identity')
    return lock


def put_lock(store, path):
    validate_lock(path, store)
    return store.put(ASSET, path)['digest']


def get_lock(store, path, digest, *, require_dukascopy=True):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as directory:
        temporary = Path(directory) / 'lock.json'
        store.get(ASSET, temporary, digest)
        validate_lock(temporary, store, require_dukascopy=require_dukascopy)
        os.replace(temporary, path)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['put', 'get', 'restore'])
    parser.add_argument('--lock', type=Path, default=Path('.marketforge/lock.json'))
    parser.add_argument('--digest', default=os.environ.get('MF_LOCK_ASSET_DIGEST'))
    args = parser.parse_args()
    store = ReleaseArtifactStore(os.environ['GITHUB_REPOSITORY'],
                                 int(os.environ['MF_RELEASE_ID']),
                                 os.environ['MF_VERSION'], os.environ['MF_COMMIT'])
    if args.command == 'restore':
        store.check_release(write=True)
        assets = store.assets()
        row = assets.get(ASSET)
        if row is not None:
            get_lock(store, args.lock, row['digest'])
            lock = validate_lock(args.lock, store)
            allowed = {ASSET, 'marketforge-suite-evidence.zip'}
            if lock.get('dsl_sources'):
                allowed.add('marketforge-dsl-runtime.zip')
            allowed.update(name + '.zip' for name in mf.expected_cells(lock))
            if {name for name in assets if not diagnostic_asset(name)} - allowed:
                raise ValueError('Unexpected draft assets')
        elif assets:
            raise ValueError('Draft assets require a frozen baseline')
        with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
            stream.write(f"restored={'true' if row is not None else 'false'}\n")
    elif args.command == 'put':
        digest = put_lock(store, args.lock)
        with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
            stream.write(f'lock_asset_digest={digest}\n')
    else:
        if not args.digest:
            parser.error('get requires a pinned asset digest')
        get_lock(store, args.lock, args.digest)


if __name__ == '__main__':
    main()
