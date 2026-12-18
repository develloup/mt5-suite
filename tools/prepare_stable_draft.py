"""Transfer the promoted stable recipe to a private draft build store."""
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marketforge as mf
from artifact_store import ReleaseArtifactStore, STABLE
from release_lock import put_lock


def prepare(repository, path, create=ReleaseArtifactStore.create_stable):
    lock = mf.validate(mf.read(path), locked=True)
    if not STABLE.fullmatch(lock['version']) or not lock.get('promotion'):
        raise ValueError('Expected promoted stable lock')
    store = create(repository, lock['version'], lock['suite_commit'])
    return store.release_id, put_lock(store, path)


if __name__ == '__main__':
    release_id, digest = prepare(os.environ['GITHUB_REPOSITORY'], Path('.marketforge/lock.json'))
    with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
        stream.write(f'release_id={release_id}\nlock_asset_digest={digest}\n')
