#!/usr/bin/env python3
"""Transport for immutable RC assets. Workflow orchestration is deliberately separate."""
import argparse
from abc import ABC, abstractmethod
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
from urllib.parse import quote

RC = re.compile(r'v\d+\.\d+\.\d+-rc[1-9]\d*\Z')
STABLE = re.compile(r'v\d+\.\d+\.\d+\Z')
SHA = re.compile(r'[0-9a-f]{40}\Z')
NAME = re.compile(r'[A-Za-z0-9][A-Za-z0-9_.-]{0,199}\Z')
LIMIT = 2 * 1024**3


def fingerprint(path):
    with Path(path).open('rb') as stream:
        return 'sha256:' + hashlib.file_digest(stream, 'sha256').hexdigest()


def asset_name(name):
    if not NAME.fullmatch(name) or name.endswith('.'):
        raise ValueError('Invalid asset name: ' + name)
    return name


def diagnostic_asset(name):
    return bool(re.fullmatch(r"diagnostics-(?:cpp|python|package|verify|assembly)(?:-[A-Za-z0-9_.-]+)?-[0-9]+-[0-9]+\.zip", name)) and len(name) <= 200


class ArtifactStore(ABC):
    @abstractmethod
    def put(self, name, source):
        """Store a file without overwriting different content."""

    @abstractmethod
    def get(self, name, destination, digest):
        """Retrieve and verify a file before making it available."""


class GitHubTransport:
    def request(self, endpoint, method='GET', data=None):
        cmd = ['gh', 'api', '--method', method, endpoint]
        if data is not None:
            cmd += ['--input', '-']
        result = subprocess.run(cmd, input=json.dumps(data).encode() if data is not None else None,
                                stdout=subprocess.PIPE, check=True)
        return json.loads(result.stdout) if result.stdout else None

    def upload(self, repository, release_id, name, source):
        endpoint = (f'https://uploads.github.com/repos/{repository}/releases/'
                    f'{release_id}/assets?name={quote(name, safe="")}')
        result = subprocess.check_output(['gh', 'api', '--hostname', 'github.com',
                                          '--method', 'POST', endpoint, '-H',
                                          'Content-Type: application/octet-stream',
                                          '--input', str(source)])
        return json.loads(result)

    def download(self, repository, asset_id, destination):
        with Path(destination).open('wb') as stream:
            subprocess.run(['gh', 'api', f'repos/{repository}/releases/assets/{asset_id}',
                            '-H', 'Accept: application/octet-stream'], stdout=stream, check=True)


class ReleaseArtifactStore(ArtifactStore):
    def __init__(self, repository, release_id, version, commit, transport=None):
        if not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository):
            raise ValueError('Invalid repository')
        if not (RC.fullmatch(version) or STABLE.fullmatch(version)) or not SHA.fullmatch(commit):
            raise ValueError('Expected release version and pinned Suite commit')
        if type(release_id) is not int or release_id <= 0:
            raise ValueError('Expected positive release ID')
        self.repository, self.release_id = repository, release_id
        self.version, self.commit = version, commit
        self.api = transport or GitHubTransport()
        self.endpoint = f'repos/{repository}/releases/{release_id}'

    @property
    def marker(self):
        kind = 'RC' if RC.fullmatch(self.version) else 'stable build'
        return f'MarketForge {kind} storage v1\nSuite commit: {self.commit}'

    @classmethod
    def create(cls, repository, version, commit, transport=None):
        if not RC.fullmatch(version):
            raise ValueError('Expected RC version')
        return cls._create(repository, version, commit, transport)

    @classmethod
    def create_stable(cls, repository, version, commit, transport=None):
        if not STABLE.fullmatch(version):
            raise ValueError('Expected stable version')
        return cls._create(repository, version, commit, transport)

    @classmethod
    def _create(cls, repository, version, commit, transport=None):
        # Validate before performing any mutation. No automatic reuse of an old draft.
        store = cls(repository, 1, version, commit, transport)
        page = 1
        while True:
            rows = store.api.request(f'repos/{repository}/releases?per_page=100&page={page}')
            if any(row['tag_name'] == version for row in rows):
                raise ValueError('Release already exists; use its explicit release ID')
            if len(rows) < 100:
                break
            page += 1
        release = store.api.request(f'repos/{repository}/releases', 'POST', {
            'tag_name': version, 'target_commitish': commit, 'name': version,
            'body': store.marker, 'draft': True, 'prerelease': bool(RC.fullmatch(version)), 'make_latest': 'false'})
        store.release_id = release['id']
        store.endpoint = f'repos/{repository}/releases/{store.release_id}'
        store.check_release(write=True)
        return store

    @classmethod
    def resume_baseline(cls, repository, release_id, version, commit, transport=None):
        """Resume a draft; the frozen lock and each cell are checked downstream."""
        store = cls(repository, release_id, version, commit, transport)
        store.check_release(write=True)
        assets = store.assets()
        if assets and 'marketforge-suite-lock.json' not in assets:
            raise ValueError('Draft assets require a frozen baseline')
        return store

    def check_release(self, write=False):
        release = self.api.request(self.endpoint)
        if (release['id'] != self.release_id or release['tag_name'] != self.version
                or release.get('body') != self.marker
                or release.get('prerelease') is not bool(RC.fullmatch(self.version))
                or release.get('target_commitish') != self.commit):
            raise ValueError('Release does not match the storage identity')
        if write and release.get('draft') is not True:
            raise ValueError('Published release is immutable')
        return release

    def assets(self):
        self.check_release()
        result = {}
        page = 1
        while True:
            rows = self.api.request(f'{self.endpoint}/assets?per_page=100&page={page}')
            for row in rows:
                if row['name'] in result:
                    raise ValueError('Duplicate release asset name')
                result[row['name']] = row
            if len(rows) < 100:
                return result
            page += 1

    @staticmethod
    def verify_metadata(row, name, size, digest):
        if (row['name'] != name or row.get('state') != 'uploaded'
                or row.get('size') != size or row.get('digest') != digest):
            raise ValueError('Asset metadata mismatch: ' + name)

    def put(self, name, source):
        asset_name(name)
        source = Path(source)
        size = source.stat().st_size
        if not source.is_file() or not 0 < size < LIMIT:
            raise ValueError('Asset must be a nonempty file smaller than 2 GiB')
        digest = fingerprint(source)
        self.check_release(write=True)
        existing = self.assets().get(name)
        if existing is None:
            existing = self.api.upload(self.repository, self.release_id, name, source)
        self.verify_metadata(existing, name, size, digest)
        return {'name': name, 'id': existing['id'], 'size': size, 'digest': digest}

    def get(self, name, destination, digest):
        asset_name(name)
        if not re.fullmatch(r'sha256:[0-9a-f]{64}', digest):
            raise ValueError('Expected pinned SHA-256 digest')
        row = self.assets()[name]
        self.verify_metadata(row, name, row['size'], digest)
        destination = Path(destination)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as stream:
            temporary = Path(stream.name)
        try:
            self.api.download(self.repository, row['id'], temporary)
            if temporary.stat().st_size != row['size'] or fingerprint(temporary) != digest:
                raise ValueError('Downloaded asset failed integrity check: ' + name)
            os.replace(temporary, destination)
        finally:
            temporary.unlink(missing_ok=True)
        return destination


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', default=os.environ.get('GITHUB_REPOSITORY'), required=not os.environ.get('GITHUB_REPOSITORY'))
    parser.add_argument('--version', required=True)
    parser.add_argument('--commit', required=True)
    parser.add_argument('--release-id', type=int)
    sub = parser.add_subparsers(dest='command', required=True)
    sub.add_parser('create')
    sub.add_parser('list')
    put = sub.add_parser('put')
    put.add_argument('name'); put.add_argument('source', type=Path)
    get = sub.add_parser('get')
    get.add_argument('name'); get.add_argument('destination', type=Path); get.add_argument('--digest', required=True)
    args = parser.parse_args()
    if args.command == 'create':
        if args.release_id is not None:
            parser.error('create does not accept a release ID')
        store = ReleaseArtifactStore.create(args.repository, args.version, args.commit)
        print(json.dumps({'release_id': store.release_id}))
        return
    store = ReleaseArtifactStore(args.repository, args.release_id, args.version, args.commit)
    if args.command == 'list':
        print(json.dumps(store.assets(), indent=2))
    elif args.command == 'put':
        print(json.dumps(store.put(args.name, args.source)))
    else:
        store.get(args.name, args.destination, args.digest)


if __name__ == '__main__':
    main()
