"""Import verified third-party wheel candidates, never a previous RC's build result."""
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from artifact_archive import unpack
from artifact_store import ReleaseArtifactStore, RC, fingerprint
from cell_provenance import verify_record
from release_lock import ASSET, get_lock, validate_lock
import marketforge as mf


def import_wheels(source, target, name, destination):
    old = RC.fullmatch(source.version)
    new = RC.fullmatch(target.version)
    if (not old or not new or source.repository != target.repository
            or source.release_id == target.release_id
            or source.version.split('-rc')[0] != target.version.split('-rc')[0]
            or int(source.version.split('-rc')[1]) >= int(target.version.split('-rc')[1])):
        raise ValueError('Reuse requires an earlier RC of the same release cycle')
    target.check_release(write=True)
    rows = source.assets()
    destination = Path(destination)
    destination.mkdir(parents=True, exist_ok=False)
    if name not in rows:
        return {'source_release_id': source.release_id, 'asset': name, 'wheels': {}}
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        lock_path = root / 'lock.json'
        # Earlier RCs may predate the npm graph. This is read-only wheel reuse,
        # never restoration of the new release baseline.
        get_lock(source, lock_path, rows[ASSET]['digest'], require_dukascopy=False)
        lock = validate_lock(lock_path, source, require_dukascopy=False)
        cell = name.removesuffix('.zip')
        if cell not in mf.expected_cells(lock) or not cell.startswith('marketforge-python-'):
            raise ValueError('Not a Python cell of the source baseline')
        archive = root / 'cell.zip'
        source.get(name, archive, rows[name]['digest'])
        unpack(archive, root / 'cell')
        record = verify_record(root / 'cell', lock=lock, cell=cell,
                               dependencies={ASSET: fingerprint(lock_path)})
        summary = json.loads((root / 'cell/summary.json').read_text(encoding='utf-8'))
        if summary.get('success') is not True:
            raise ValueError('Source Python cell was not successful')
        excluded = {re.sub(r'[-_.]+', '-', n).lower() for n in mf.PYTHON_COMPONENTS.values()} | {'torch'}
        wheels = {}
        for path in sorted((root / 'cell/wheelhouse').glob('*.whl')):
            distribution = re.sub(r'[-_.]+', '-', path.name.split('-')[0]).lower()
            if distribution in excluded:
                continue
            shutil.copyfile(path, destination / path.name)
            wheels[path.name] = fingerprint(path)
        current = source.assets()
        for key in (ASSET, name):
            if current[key] != rows[key]:
                raise ValueError('Source asset changed during reuse')
        return {'source_release_id': source.release_id, 'asset': name,
                'asset_digest': rows[name]['digest'], 'fingerprint': record['fingerprint'], 'wheels': wheels}


def main():
    target = ReleaseArtifactStore(os.environ['GITHUB_REPOSITORY'], int(os.environ['MF_RELEASE_ID']),
                                  os.environ['MF_VERSION'], os.environ['MF_COMMIT'])
    source_id = int(os.environ['MF_REUSE_RELEASE_ID'])
    row = target.api.request(f'repos/{target.repository}/releases/{source_id}')
    source = ReleaseArtifactStore(target.repository, source_id, row['tag_name'], row['target_commitish'], target.api)
    report = import_wheels(source, target, os.environ['MF_ASSET_NAME'], '.marketforge/reuse-wheels')
    Path('.marketforge/reuse-wheels.json').write_text(json.dumps(report, indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
