"""Read-only, fail-closed reuse decision for a single draft build cell."""
from pathlib import Path
import tempfile

from artifact_archive import unpack
from artifact_store import asset_name, fingerprint, LIMIT
from build_fingerprint import build_fingerprint
from cell_provenance import verify_record
from release_lock import ASSET, validate_lock


def reusable_cell(store, name, lock_path, *, environment, dependencies=None):
    """Return verified asset metadata, or None only when the asset is absent.

    Conflicts and transport failures propagate; never delete or overwrite assets.
    Environment must be independently measured by the caller before reuse.
    """
    asset_name(name)
    if not name.endswith('.zip') or name == '.zip':
        raise ValueError('Expected cell ZIP asset')
    store.check_release(write=True)
    lock = validate_lock(lock_path, store)
    digest = fingerprint(lock_path)
    assets = store.assets()
    store.verify_metadata(assets[ASSET], ASSET, Path(lock_path).stat().st_size, digest)
    deps = dict(dependencies or {})
    if ASSET in deps and deps[ASSET] != digest:
        raise ValueError('Conflicting baseline digest')
    deps[ASSET] = digest
    cell = name.removesuffix('.zip')
    build_fingerprint(lock=lock, cell=cell, environment=environment, dependencies=deps)
    row = assets.get(name)
    if row is None:
        return None
    if type(row.get('size')) is not int or not 0 < row['size'] < LIMIT:
        raise ValueError('Invalid cell asset size')
    store.verify_metadata(row, name, row['size'], row['digest'])
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / 'cell.zip'
        store.get(name, archive, row['digest'])
        root = Path(tmp) / 'cell'
        unpack(archive, root)
        record = verify_record(root, lock=lock, cell=cell,
                               environment=environment, dependencies=deps)
    store.check_release(write=True)
    current = store.assets()
    for key in (ASSET, name):
        if any(current[key].get(field) != assets[key].get(field)
               for field in ('id', 'name', 'state', 'size', 'digest')):
            raise ValueError('Asset changed during resume verification: ' + key)
    return dict(name=name, id=row['id'], size=row['size'], digest=row['digest'],
                fingerprint=record['fingerprint'])
