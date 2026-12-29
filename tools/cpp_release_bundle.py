"""Transfer successful native packages and reports to a draft RC."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from artifact_archive import pack
from artifact_store import ReleaseArtifactStore
from cell_provenance import record_build, native_environment
from cell_resume import reusable_cell
from replay_fixture_transport import ARCHIVE_NAME, NATIVE_REPORTS, require_archive


def put_cpp(store, name, root, *, lock_path=None):
    root = Path(root)
    reports = root / NATIVE_REPORTS
    packages = root / 'cpp-validation/packages'
    if json.loads((reports / 'summary.json').read_text(encoding='utf-8')).get('success') is not True:
        raise ValueError('Native build did not succeed')
    if not (reports / 'marketforge-versions.json').is_file():
        raise ValueError('Missing native version report')
    archives = sorted(packages.glob('*.zip'))
    if not archives:
        raise ValueError('Missing native packages')
    require_archive(reports / ARCHIVE_NAME)
    files = sorted(p for p in reports.rglob('*') if p.is_file()) + archives
    files += sorted(p for p in root.glob('cpp-deps/vcpkg/buildtrees/**/*.log') if p.is_file())
    with tempfile.TemporaryDirectory() as tmp:
        stage = Path(tmp) / 'stage'
        stage.mkdir()
        for path in files:
            if path.is_symlink() or not path.resolve().is_relative_to(root.resolve()):
                raise ValueError(f'Unsafe native output: {path}')
            target = stage / path.relative_to(root)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target)
        if lock_path is not None:
            record_build(stage, store, name, lock_path, native=True)
        archive = Path(tmp) / 'native.zip'
        pack(stage, archive)
        return store.put(name, archive)


if __name__ == '__main__':
    store = ReleaseArtifactStore(os.environ['GITHUB_REPOSITORY'],
                                 int(os.environ['MF_RELEASE_ID']),
                                 os.environ['MF_VERSION'], os.environ['MF_COMMIT'])
    name = os.environ['MF_ASSET_NAME']
    lock_path = Path('.marketforge/lock.json')
    if sys.argv[1:] == ['--check-reuse']:
        reused = reusable_cell(store, name, lock_path, environment=native_environment())
        with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
            stream.write(f"reused={'true' if reused else 'false'}\n")
        print('Reusing verified native cell' if reused else 'Native build required')
    elif not sys.argv[1:]:
        print(put_cpp(store, name, '.', lock_path=lock_path))
    else:
        raise SystemExit('Unknown arguments')
