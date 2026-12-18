#!/usr/bin/env python3
"""Prepare a new Suite RC from the latest published stable release.

This tool only changes the maintained manifest, never a candidate lock or tag.
The default is a read-only plan; --write writes the manifest for review/commit.
"""
import argparse
import copy
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('release_suite', ROOT / 'tools/release_suite.py')
release = importlib.util.module_from_spec(spec)
spec.loader.exec_module(release)
mf = release.mf


def parts(version):
    parsed = mf.versions(version)
    return tuple(map(int, parsed['numeric'].split('.')))


def published_base(api, repository):
    """Select by numeric version, not GitHub's date/latest flag or bare tags."""
    stable = []
    page = 1
    while True:
        rows = api.get(f'repos/{repository}/releases?per_page=100&page={page}')
        if not isinstance(rows, list):
            raise ValueError('Invalid Suite release listing')
        for row in rows:
            tag = row.get('tag_name', '')
            if (mf.VERSION.fullmatch(tag) and not mf.versions(tag)['prerelease']
                    and not row.get('draft') and not row.get('prerelease')):
                stable.append(tag)
        if len(rows) < 100:
            break
        page += 1
    if not stable:
        raise ValueError('No published stable MarketForge release found')
    version = max(stable, key=parts)
    sha = release.peel_tag(api, repository, version)
    if sha is None:
        raise ValueError('Latest stable release lacks its tag: ' + version)
    receipt = release.contents(api, repository, 'releases/' + version + '.json', sha)
    if receipt.get('version') != version:
        raise ValueError('Latest stable release has an inconsistent promotion receipt')
    candidate = receipt['candidate']
    # Verify the Suite-owned promotion recipe, not just the tag spelling.
    # No credentials for individual component repositories are needed here.
    stored = release.contents(api, repository, 'suite.json', sha)
    expected = release.stable_manifest(candidate, 'suite.json', receipt.get('tooling_commit'),
                                       historical_receipt=True)
    if stored != expected or stored['version'] != version:
        raise ValueError('Latest stable release has an inconsistent promotion manifest')
    return version


def prepare_manifest(current, base, bump):
    """Pure version transition. Keep the existing source configuration intact."""
    mf.validate(current)
    if {'suite_commit', 'promotion', 'python_dependencies', 'native_backend_provenance'} & current.keys():
        raise ValueError('Use the maintained manifest, not a frozen or promoted recipe')
    if mf.versions(base)['prerelease']:
        raise ValueError('The release base must be stable')
    cur = current['version']
    old = parts(base)
    current_parts = parts(cur)
    if current_parts < old:
        raise ValueError('Manifest predates the latest stable release; update the checkout first')
    if bump == 'rc':
        match = mf.VERSION.fullmatch(cur)
        if current_parts <= old or not match.group(4):
            raise ValueError('No open release cycle; choose patch, minor or major')
        target = 'v' + '.'.join(map(str, current_parts)) + '-rc' + str(int(match.group(4)) + 1)
    else:
        major, minor, patch = old
        numbers = {'patch': (major, minor, patch + 1),
                   'minor': (major, minor + 1, 0),
                   'major': (major + 1, 0, 0)}
        if bump not in numbers:
            raise ValueError('Unknown version increment: ' + bump)
        target = 'v' + '.'.join(map(str, numbers[bump])) + '-rc1'
        if current_parts > old and cur != target:
            raise ValueError('Another release cycle or later RC is already open; do not reset it')
    value = copy.deepcopy(current)
    value['version'] = target
    value.setdefault('verification', {})['upgrade_from'] = base
    return mf.validate(value)


def check_available(api, repository, version):
    """Never reuse an existing RC or start a cycle over a reserved stable tag."""
    stable = 'v' + mf.versions(version)['numeric']
    for tag in (stable, version):
        if release.peel_tag(api, repository, tag) is not None:
            raise ValueError('Release tag already exists: ' + tag)
        if api.get(f'repos/{repository}/releases/tags/{tag}', missing=True) is not None:
            raise ValueError('Release (including draft) already exists: ' + tag)
    if release.contents(api, repository, 'candidates/' + version + '.json',
                        'marketforge-candidates', missing=True) is not None:
        raise ValueError('RC already has a recorded baseline: ' + version)


def atomic_write(path, value):
    """Preserve the previous manifest if writing the replacement fails."""
    path = Path(path)
    name = None
    try:
        with tempfile.NamedTemporaryFile(mode='w', encoding='utf-8', newline='\n',
                                        dir=path.parent, delete=False) as stream:
            name = Path(stream.name)
            json.dump(value, stream, indent=2)
            stream.write('\n')
        name.chmod(path.stat().st_mode & 0o777)
        os.replace(name, path)
    finally:
        if name is not None:
            name.unlink(missing_ok=True)


def plan(api, repository, current, bump, expected_base=None):
    if not mf.REPO.fullmatch(repository):
        raise ValueError('Specify a Suite repository as owner/name')
    base = published_base(api, repository)
    if expected_base is not None and base != expected_base:
        raise ValueError('Latest published stable release is ' + base + ', not ' + expected_base)
    new = prepare_manifest(current, base, bump)
    if new != current:
        check_available(api, repository, new['version'])
    return new, {'base': base, 'previous': current['version'], 'version': new['version'],
                 'changed': new != current}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bump', choices=('patch', 'minor', 'major', 'rc'), required=True)
    parser.add_argument('--repository', default=os.environ.get('GITHUB_REPOSITORY', ''))
    parser.add_argument('--base', help='Assert the expected latest stable version (not an override)')
    parser.add_argument('--manifest', type=Path, default=ROOT / 'suite.json')
    parser.add_argument('--write', action='store_true', help='Update the manifest; default is dry-run')
    args = parser.parse_args()
    try:
        current = mf.read(args.manifest)
        new, result = plan(release.GitHub(), args.repository, current, args.bump, args.base)
        if args.write and result['changed']:
            if mf.read(args.manifest) != current:
                raise ValueError('Manifest changed during preparation; retry on a current checkout')
            atomic_write(args.manifest, new)
        print(json.dumps({**result, 'written': args.write and result['changed']}, indent=2))
        if os.environ.get('GITHUB_OUTPUT'):
            with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
                for key, value in result.items():
                    stream.write(f"{key}={str(value).lower() if isinstance(value, bool) else value}\n")
        return 0
    except (ValueError, RuntimeError, OSError, KeyError) as exc:
        print('ERROR: ' + str(exc), file=sys.stderr)
        return 1


if __name__ == '__main__':
    sys.exit(main())
