#!/usr/bin/env python3
"""Upload or retrieve directory bundles using pinned RC asset identities."""
import argparse
import json
from pathlib import Path
import tempfile

from artifact_archive import pack, unpack, select_assets
from artifact_store import ReleaseArtifactStore, asset_name


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', required=True)
    parser.add_argument('--version', required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--release-id', required=True, type=int)
    sub = parser.add_subparsers(dest='command', required=True)
    put = sub.add_parser('put-directory')
    put.add_argument('name'); put.add_argument('source', type=Path)
    get = sub.add_parser('get-directory')
    get.add_argument('name'); get.add_argument('destination', type=Path)
    get.add_argument('--digest', required=True)
    many = sub.add_parser('get-pattern')
    many.add_argument('pattern'); many.add_argument('destination', type=Path)
    many.add_argument('--index', required=True, type=Path)
    args = parser.parse_args()
    store = ReleaseArtifactStore(args.repository, args.release_id, args.version, args.commit)
    if args.command == 'get-pattern':
        index = json.loads(args.index.read_text(encoding='utf-8'))
        names = select_assets(index, args.pattern)
        for name in names:
            asset_name(name)
        for name in names:
            store.get(name, args.destination / name, index[name])
    else:
        asset_name(args.name)
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / 'bundle.zip'
            if args.command == 'put-directory':
                pack(args.source, archive)
                print(json.dumps(store.put(args.name, archive)))
            else:
                store.get(args.name, archive, args.digest)
                unpack(archive, args.destination)


if __name__ == '__main__':
    main()
