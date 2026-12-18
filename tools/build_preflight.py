"""Read-only storage diagnostics before allocating expensive build runners."""
import os
import shutil
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from artifact_store import GitHubTransport


def check(repository, backend, api):
    if backend != 'github-release':
        raise ValueError('Unknown artifact backend: ' + backend)
    api.request('repos/' + repository)
    api.request('repos/' + repository + '/releases?per_page=1')
    return 'Release API readable; write access is checked by draft creation. Actions artifact quota is not used.'


if __name__ == '__main__':
    if not shutil.which('gh') or not os.environ.get('GH_TOKEN'):
        raise SystemExit('Preflight requires gh and GH_TOKEN')
    print(check(os.environ['GITHUB_REPOSITORY'], os.environ['MF_ARTIFACT_BACKEND'], GitHubTransport()))
