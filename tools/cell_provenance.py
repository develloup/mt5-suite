"""Record and verify build-cell provenance inside release bundles."""
import json
import os
import platform
from pathlib import Path
import sys

from artifact_store import fingerprint
from build_fingerprint import build_fingerprint, canonical

RECORD = 'marketforge-cell-provenance.json'


def inventory(root):
    root = Path(root)
    result = {}
    for path in sorted(root.rglob('*')):
        if path.is_symlink():
            raise ValueError(f'Unsafe provenance entry: {path}')
        if path.is_file() and path != root / RECORD:
            result[path.relative_to(root).as_posix()] = fingerprint(path)
    if not result:
        raise ValueError('Empty cell inventory')
    return result


def measured_environment():
    result = {'python': sys.version, 'platform': platform.platform(),
              'machine': platform.machine()}
    for key in ('ImageOS', 'ImageVersion', 'RUNNER_OS', 'RUNNER_ARCH'):
        if os.environ.get(key):
            result[key] = os.environ[key]
    return result


def python_environment():
    from importlib.metadata import PackageNotFoundError, version
    try:
        bootstrap_pip = version('pip')
    except PackageNotFoundError as exc:
        # A release build cannot claim an unmeasured bootstrap tool version.
        raise ValueError('Missing pip metadata in the Python build interpreter; use a pip-enabled environment') from exc
    return dict(measured_environment(), bootstrap_pip=bootstrap_pip,
                python_resume_schema='1')


def native_environment():
    import shutil
    import subprocess
    windows = platform.system() == 'Windows'
    result = dict(measured_environment(), native_resume_schema='1')
    commands = ('cl', 'link') if windows else (os.environ.get('CC', 'gcc-14'), os.environ.get('CXX', 'g++-14'))
    for command in (*commands, 'cmake', 'ninja'):
        executable = shutil.which(command)
        if not executable:
            raise ValueError(f'Missing native tool: {command}')
        result[command] = fingerprint(Path(executable).resolve())
    if windows:
        for key in ('VCToolsVersion', 'WindowsSDKVersion'):
            if not os.environ.get(key):
                raise ValueError(f'Missing native toolchain identity: {key}')
            result[key] = os.environ[key]
    else:
        for command in commands:
            result[command + '_version'] = subprocess.check_output(
                [command, '-dumpfullversion'], text=True).strip()
    return result


def write_record(root, *, lock, cell, environment, dependencies):
    root = Path(root)
    path = root / RECORD
    if path.exists():
        raise ValueError('Cell provenance already exists')
    record = dict(schema=1, cell=cell, environment=environment,
                  dependencies=dependencies, files=inventory(root),
                  fingerprint=build_fingerprint(lock=lock, cell=cell,
                      environment=environment, dependencies=dependencies))
    path.write_bytes(canonical(record) + b'\n')
    return record


def verify_record(root, *, lock, cell, environment=None, dependencies=None):
    root = Path(root)
    record = json.loads((root / RECORD).read_text(encoding='utf-8'))
    if record.get('schema') != 1 or record.get('cell') != cell:
        raise ValueError('Wrong cell provenance identity')
    if environment is not None and record['environment'] != environment:
        raise ValueError('Cell environment differs')
    if dependencies is not None and record['dependencies'] != dependencies:
        raise ValueError('Cell dependencies differ')
    expected = build_fingerprint(lock=lock, cell=cell,
        environment=record['environment'], dependencies=record['dependencies'])
    if record['fingerprint'] != expected or record['files'] != inventory(root):
        raise ValueError('Cell provenance or inventory mismatch')
    return record


def record_build(root, store, name, lock_path, *, native=False):
    from release_lock import validate_lock, ASSET
    lock = validate_lock(lock_path, store)
    digest = fingerprint(lock_path)
    row = store.assets()[ASSET]
    store.verify_metadata(row, ASSET, Path(lock_path).stat().st_size, digest)
    environment = measured_environment()
    root = Path(root)
    if native:
        summary = json.loads((root / 'cpp-validation/reports/summary.json').read_text(encoding='utf-8'))
        if not summary.get('compilers'):
            raise ValueError('Missing measured native compilers')
        environment = native_environment()
        # Actual CMake compiler identities remain in the hashed summary.
    else:
        # The installed inventory is output evidence, not a pre-build input.
        fingerprint(root / 'environment.json')
        environment = python_environment()
    return write_record(root, lock=lock, cell=name.removesuffix('.zip'),
                        environment=environment, dependencies={ASSET: digest})
