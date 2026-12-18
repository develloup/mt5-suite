"""Retain the exact validated DSL inputs as a permanent release asset."""
import sys
from pathlib import Path
import shutil
import tempfile
sys.path.insert(0, str(Path(__file__).resolve().parent))
import marketforge as mf
from artifact_archive import pack, unpack
from install_dsl_runtime import validate_inputs
from verify_dsl_rebuild_ci import verify_wheelhouse


def retain(lock, bundle, output):
    version = lock['version']
    build = lock['build']
    cell = bundle / f'marketforge-python-{build["linux_runner"]}-{build["tool_python"]}-base'
    runtime = output / f'marketforge-{version}-dsl-python-runtime.json'
    verify_wheelhouse(cell, runtime)
    _, owned, external, report = validate_inputs(cell)
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / 'inputs'
        stage.mkdir()
        for source in [report, report.parent / 'dsl-wheelhouse-selection.json',
                       *(p for _, p in owned.values()), *(p for _, p in external.values())]:
            target = stage / source.relative_to(report.parent)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        verify_wheelhouse(stage, runtime)
        pack(stage, output / f'marketforge-{version}-dsl-wheelhouse.zip')


def restore(version, published, destination):
    name = f'marketforge-{version}-dsl-wheelhouse.zip'
    lock = mf.validate(mf.read(published / 'suite.lock.json'), locked=True)
    plan = mf.read(published / 'release-assets.json')
    if lock['version'] != version or plan['version'] != version or plan['lock_digest'] != mf.digest(lock):
        raise ValueError('Published wheelhouse baseline mismatch')
    entry = plan['assets'][name]
    archive = published / name
    if mf.file_sha256(archive) != entry['sha256'] or archive.stat().st_size != entry['size']:
        raise ValueError('Published wheelhouse checksum mismatch')
    unpack(archive, destination)
    verify_wheelhouse(destination, published / f'marketforge-{version}-dsl-python-runtime.json')


if __name__ == '__main__':
    restore(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]))
