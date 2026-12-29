"""Transfer DSL and installer inputs and outputs for the draft RC workflow."""
import argparse
import os
from pathlib import Path
import shutil
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from artifact_archive import pack, unpack
from artifact_store import ReleaseArtifactStore
from release_lock import validate_lock
from downstream_resume import prepare, recorder
from replay_fixture_transport import stage as stage_replay_fixture


def retrieve(store, name, destination, assets):
    row = assets[name + '.zip']
    with tempfile.TemporaryDirectory() as tmp:
        archive = Path(tmp) / 'bundle.zip'
        store.get(name + '.zip', archive, row['digest'])
        unpack(archive, destination)


def fetch_inputs(store, lock, mode, runner, root):
    root = Path(root)
    if runner not in (lock['build']['linux_runner'], lock['build']['windows_runner']):
        raise ValueError('Unknown runner')
    assets = store.assets()
    if mode == 'dsl':
        if runner != lock['build']['linux_runner']:
            raise ValueError('DSL requires Linux')
        name = f"marketforge-python-{runner}-{lock['build']['tool_python']}-base"
        retrieve(store, name, root / 'dsl-python', assets)
    else:
        retrieve(store, f'marketforge-cpp-{runner}', root / 'package-input/native', assets)
        for minor in lock['python']['supported_versions']:
            for profile in lock['python']['profiles']:
                name = f'marketforge-python-{runner}-{minor}-{profile}'
                retrieve(store, name, root / 'package-input/python' / name, assets)


def publish_outputs(store, mode, runner, root, record=None):
    root = Path(root)
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        if mode == 'dsl':
            outputs = [('marketforge-dsl', root / 'dsl-release')]
            runtime = tmp / 'runtime'
            runtime.mkdir()
            shutil.copy2(root / 'dsl-python-runtime.json', runtime)
            outputs.append(('marketforge-dsl-runtime', runtime))
        else:
            source = root / 'suite-packaging'
            stage = tmp / 'installer'
            stage.mkdir()
            shutil.copytree(source / 'dist', stage / 'dist')
            for path in source.glob('*.json'):
                shutil.copy2(path, stage)
            if not any(p.is_file() for p in (stage / 'dist').iterdir()):
                raise ValueError('Missing installer')
            stage_replay_fixture(root / 'package-input/native', stage)
            outputs = [(f'marketforge-installers-{runner}', stage)]
        for name, directory in outputs:
            if not any(p.is_file() for p in directory.rglob('*')):
                raise ValueError(f'Empty output: {name}')
            archive = tmp / (name + '.zip')
            if record:
                record(name, directory)
            pack(directory, archive)
            store.put(name + '.zip', archive)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['fetch', 'publish'])
    parser.add_argument('mode', choices=['dsl', 'installer'])
    args = parser.parse_args()
    store = ReleaseArtifactStore(os.environ['GITHUB_REPOSITORY'], int(os.environ['MF_RELEASE_ID']),
                                 os.environ['MF_VERSION'], os.environ['MF_COMMIT'])
    lock = validate_lock(Path('.marketforge/lock.json'), store)
    runner = os.environ['MF_RUNNER']
    if args.command == 'fetch':
        if not prepare(store, lock, args.mode, runner, '.'):
            fetch_inputs(store, lock, args.mode, runner, '.')
    else:
        publish_outputs(store, args.mode, runner, '.', recorder(store, lock, args.mode, runner, '.'))


if __name__ == '__main__':
    main()
