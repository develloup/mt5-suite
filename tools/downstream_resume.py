"""Digest-bound resume for downstream release cells."""
from pathlib import Path
import json
import os

from artifact_store import fingerprint
from cell_provenance import measured_environment, write_record
from cell_resume import reusable_cell
from release_lock import ASSET


def inputs(lock, mode, runner):
    if runner not in (lock['build']['linux_runner'], lock['build']['windows_runner']):
        raise ValueError('Unknown runner')
    if mode == 'dsl':
        if runner != lock['build']['linux_runner']:
            raise ValueError('DSL requires Linux')
        return [f"marketforge-python-{runner}-{lock['build']['tool_python']}-base.zip"]
    if mode == 'installer':
        return [f'marketforge-cpp-{runner}.zip'] + [
            f'marketforge-python-{runner}-{minor}-{profile}.zip'
            for minor in lock['python']['supported_versions'] for profile in lock['python']['profiles']]
    if mode == 'verify':
        return [f'marketforge-installers-{runner}.zip']
    raise ValueError('Unknown downstream mode')


def outputs(mode, runner):
    return {'dsl': ['marketforge-dsl.zip', 'marketforge-dsl-runtime.zip'],
            'installer': [f'marketforge-installers-{runner}.zip'],
            'verify': [f'marketforge-validation-{runner}.zip']}[mode]


def context(store, lock, mode, runner, root):
    store.check_release(write=True)
    lock_path = Path(root) / '.marketforge/lock.json'
    rows = store.assets()
    deps = {}
    required = [ASSET, *inputs(lock, mode, runner)]
    missing = [name for name in required if name not in rows]
    if missing:
        raise ValueError(f"Incomplete release inputs for {mode}/{runner}: missing {', '.join(missing)}")
    for name in required:
        row = rows[name]
        store.verify_metadata(row, name, row['size'], row['digest'])
        deps[name] = row['digest']
    if deps[ASSET] != fingerprint(lock_path):
        raise ValueError('Baseline digest differs')
    return dict(environment=dict(measured_environment(), downstream_schema='1'), dependencies=deps)


def prepare(store, lock, mode, runner, root):
    ctx = context(store, lock, mode, runner, root)
    lock_path = Path(root) / '.marketforge/lock.json'
    decisions = [reusable_cell(store, name, lock_path, **ctx) for name in outputs(mode, runner)]
    if any(decisions) and not all(decisions):
        raise ValueError('Partial downstream output group; refusing to overwrite')
    reused = all(decisions)
    if not reused:
        (Path(root) / '.marketforge' / (mode + '-resume.json')).write_text(json.dumps(ctx), encoding='utf-8')
    with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
        stream.write(f'reused={str(reused).lower()}\n')
    return reused


def recorder(store, lock, mode, runner, root):
    saved = json.loads((Path(root) / '.marketforge' / (mode + '-resume.json')).read_text(encoding='utf-8'))
    if saved != context(store, lock, mode, runner, root):
        raise ValueError('Downstream build inputs changed')
    def record(name, directory):
        write_record(directory, lock=lock, cell=name.removesuffix('.zip'), **saved)
    return record
