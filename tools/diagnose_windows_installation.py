#!/usr/bin/env python3
"""Read an existing locked installer, without creating or changing release assets."""
import os
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
from artifact_store import ReleaseArtifactStore
from release_lock import get_lock, validate_lock
from release_assembly import fetch


def main():
    if (sys.platform != 'win32' or os.environ.get('GITHUB_ACTIONS') != 'true'
            or os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted'):
        raise ValueError('Run installer diagnostics only on disposable Windows GitHub-hosted runners')
    store=ReleaseArtifactStore(os.environ['GITHUB_REPOSITORY'],int(os.environ['MF_RELEASE_ID']),
                               os.environ['MF_VERSION'],os.environ['MF_COMMIT'])
    lock_path=Path('.marketforge/lock.json')
    get_lock(store,lock_path,os.environ['MF_LOCK_ASSET_DIGEST'])
    lock=validate_lock(lock_path,store)
    if f'{sys.version_info.major}.{sys.version_info.minor}' != lock['build']['tool_python']:
        raise ValueError('Use the locked tool Python version')
    if os.environ['MF_RUNNER'] != lock['build']['windows_runner']:
        raise ValueError('Use the locked Windows runner')
    # The release assembler's normal fetch command also performs resume
    # checks intended for write-enabled build jobs. Diagnostics only read.
    fetch(store,lock,lock['build']['windows_runner'],Path.cwd())


if __name__=='__main__':main()
