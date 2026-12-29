"""Store the same selected Python outputs as the Actions artifact transport."""
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from artifact_archive import pack
from artifact_store import ReleaseArtifactStore
from cell_provenance import record_build, python_environment
from cell_resume import reusable_cell

PATTERNS = ('*.json', '*.txt', '*.log', '*.xml', 'dist/**/*.whl',
            'dist/**/*.tar.gz', 'wheelhouse/*.whl')


def put_python(store, name, root, *, lock_path=None):
    root = Path(root)
    files = sorted({p for pattern in PATTERNS for p in root.glob(pattern) if p.is_file()})
    if not files:
        raise ValueError('No Python validation outputs')
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / 'stage'
        stage.mkdir()
        for path in files:
            if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
                raise ValueError(f'Unsafe Python output: {path}')
            target = stage / path.relative_to(root)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
        if lock_path is not None:
            record_build(stage, store, name, lock_path)
        archive = Path(tmp) / 'python.zip'
        pack(stage, archive)
        return store.put(name, archive)


if __name__ == '__main__':
    store = ReleaseArtifactStore(os.environ['GITHUB_REPOSITORY'],
                                 int(os.environ['MF_RELEASE_ID']),
                                 os.environ['MF_VERSION'], os.environ['MF_COMMIT'])
    name = os.environ['MF_ASSET_NAME']
    lock_path = Path('.marketforge/lock.json')
    if sys.argv[1:] == ['--check-reuse']:
        reused = reusable_cell(store, name, lock_path, environment=python_environment())
        with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
            stream.write(f"reused={'true' if reused else 'false'}\n")
        print('Reusing verified Python cell' if reused else 'Python build required')
    elif not sys.argv[1:]:
        print(put_python(store, name, 'validation/run', lock_path=lock_path))
    else:
        raise SystemExit('Unknown arguments')
