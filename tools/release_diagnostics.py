"""Persist failure reports in the identified draft, never in the release evidence."""
import argparse
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, str(Path(__file__).resolve().parent))
from artifact_archive import pack
from artifact_store import ReleaseArtifactStore, diagnostic_asset


def capture(path, command):
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('wb') as log:
        with subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT) as process:
            for line in process.stdout:
                log.write(line)
                log.flush()
                sys.stdout.buffer.write(line)
                sys.stdout.buffer.flush()
            return process.wait()


def upload(store, cell, run, attempt, roots):
    name = f'diagnostics-{cell}-{run}-{attempt}.zip'
    if not diagnostic_asset(name):
        raise ValueError('Invalid diagnostic identity')
    store.check_release(write=True)
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / 'reports'
        root.mkdir()
        for index, source in enumerate(map(Path, roots)):
            # Only top-level reports, never environments, payloads or binaries.
            if not source.is_dir() or source.is_symlink():
                continue
            for file in sorted(source.iterdir()):
                if (file.is_file() and not file.is_symlink() and
                        (file.suffix.lower() in {'.log', '.xml', '.txt'} or
                         file.name in {'summary.json', 'failure.json', 'command-timings.json',
                                       'installation.json', 'marketforge-versions.json'})):
                    dest = root / str(index) / file.name
                    dest.parent.mkdir(exist_ok=True)
                    shutil.copyfile(file, dest)
        if not any(root.rglob('*')):
            print('No diagnostic reports available')
            return None
        archive = Path(tmp) / name
        pack(root, archive)
        return store.put(name, archive)


def remove_diagnostics(store):
    store.check_release(write=True)
    for name, row in store.assets().items():
        if diagnostic_asset(name):
            store.check_release(write=True)
            store.api.request(f'repos/{store.repository}/releases/assets/{row["id"]}', 'DELETE')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    run = sub.add_parser('capture')
    run.add_argument('log', type=Path)
    run.add_argument('command', nargs=argparse.REMAINDER)
    put = sub.add_parser('upload')
    put.add_argument('cell')
    put.add_argument('roots', nargs='+')
    args = parser.parse_args()
    if args.action == 'capture':
        return capture(args.log, args.command)
    store = ReleaseArtifactStore(os.environ['GITHUB_REPOSITORY'], int(os.environ['MF_RELEASE_ID']),
                                 os.environ['MF_VERSION'], os.environ['MF_COMMIT'])
    print(upload(store, args.cell, os.environ['GITHUB_RUN_ID'], os.environ['GITHUB_RUN_ATTEMPT'], args.roots))
    return 0


if __name__ == '__main__':
    sys.exit(main())
