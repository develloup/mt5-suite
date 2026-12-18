"""Cache namespace for vcpkg inputs, not an authorization to reuse Suite binaries."""
import hashlib
import json
import os
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from build_fingerprint import canonical
from cell_provenance import native_environment
from artifact_store import fingerprint

ROOT = Path(__file__).resolve().parents[1]


def dependency_identity(lock, root, environment):
    root = Path(root)
    entry = lock['dependencies']['vcpkg']
    if not re.fullmatch(r'[0-9a-f]{40}', entry['commit']):
        raise ValueError('Expected pinned vcpkg commit')
    if not environment or any(not isinstance(v, str) or not v.strip()
                              for v in environment.values()):
        raise ValueError('Expected measured native environment')
    manifest = root / 'cpp/vcpkg.json'
    if json.loads(manifest.read_text(encoding='utf-8'))['builtin-baseline'] != entry['commit']:
        raise ValueError('vcpkg baseline mismatch')
    triplets = sorted((root / 'cpp/triplets').rglob('*'))
    files = [manifest, *[p for p in triplets if p.is_file()]]
    if len(files) < 2 or any(p.is_symlink() for p in files):
        raise ValueError('Missing or unsafe native dependency recipe')
    return dict(schema=1, vcpkg=entry, environment=environment,
                files={p.relative_to(root).as_posix(): fingerprint(p) for p in files})


def dependency_fingerprint(lock, root, environment):
    return hashlib.sha256(canonical(dependency_identity(lock, root, environment))).hexdigest()


def main():
    lock = json.loads((ROOT / '.marketforge/lock.json').read_text(encoding='utf-8'))
    identity = dependency_identity(lock, ROOT, native_environment())
    digest = hashlib.sha256(canonical(identity)).hexdigest()
    print('Native dependency cache fingerprint:', digest)
    with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
        stream.write(f'fingerprint={digest}\n')


if __name__ == '__main__':
    main()
