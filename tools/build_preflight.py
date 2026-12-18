"""Read-only storage diagnostics before allocating expensive build runners."""
import os
import shutil
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from artifact_store import GitHubTransport


def check(repository, backend, api):
    if backend not in ('github-actions', 'github-release'):
        raise ValueError('Unknown artifact backend: ' + backend)
    api.request('repos/' + repository)
    if backend == 'github-release':
        api.request('repos/' + repository + '/releases?per_page=1')
        return 'Release API readable; write access is checked by draft creation. Actions artifact quota is not used.'
    api.request('repos/' + repository + '/actions/artifacts?per_page=1')
    return 'Actions artifact API readable; billing quota cannot be inferred from this API. Check account billing if uploads fail.'


if __name__ == '__main__':
    if not shutil.which('gh') or not os.environ.get('GH_TOKEN'):
        raise SystemExit('Preflight requires gh and GH_TOKEN')
    print(check(os.environ['GITHUB_REPOSITORY'], os.environ['MF_ARTIFACT_BACKEND'], GitHubTransport()))
