"""Transport Common's opaque replay test data, never interpret the MarketStore."""
from pathlib import Path
import shutil

from artifact_archive import pack, unpack

GENERATOR = 'mt5-marketstore-test-fixture'
ARCHIVE_NAME = 'replay-fixture.zip'
# These are Suite-owned build-cell paths, not MarketStore layout names.
NATIVE_REPORTS = Path('cpp-validation/reports')


def require_archive(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size == 0:
        raise ValueError(f'Missing Common replay fixture archive: {path}; use the original recipe for pre-S3 cells')
    return path


def generate(common_build, store, reports, *, windows, run):
    """Use the already built and qualified Common target (Ninja single config)."""
    executable = common_build / (GENERATOR + ('.exe' if windows else ''))
    if not executable.is_file():
        raise ValueError(f'Missing Common test-support generator: {executable}; update the locked Common component')
    if store.exists() or store.is_symlink():
        raise ValueError('Replay fixture destination must be new')
    archive = reports / ARCHIVE_NAME
    if archive.exists() or archive.is_symlink():
        raise ValueError('Replay fixture archive must be new')
    run([executable, store])
    if not store.is_dir() or store.is_symlink() or not any(p.is_file() for p in store.rglob('*')):
        raise ValueError('Common generator did not produce replay test data')
    # Use the same immutable dataset for native and installed replay. Archive
    # before opening it with a consumer; do not transport generated reports.
    pack(store, archive)
    return store


def stage(native_bundle, installer_bundle):
    """Keep the data in the qualification cell, outside the actual installer."""
    source = require_archive(native_bundle / NATIVE_REPORTS / ARCHIVE_NAME)
    target = installer_bundle / ARCHIVE_NAME
    if target.exists() or target.is_symlink():
        raise ValueError('Replay fixture archive destination must be new')
    shutil.copyfile(source, target)


def restore(installer_bundle, store):
    """Extract opaque data into a fresh disposable store; no native build."""
    archive = require_archive(installer_bundle / ARCHIVE_NAME)
    unpack(archive, store)
    if not any(p.is_file() for p in store.rglob('*')):
        raise ValueError('Empty Common replay fixture archive')
    return store
