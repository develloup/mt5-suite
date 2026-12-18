"""Remove only redundant artifacts of this successful Suite run."""
import argparse
import json
import os
from pathlib import Path
import subprocess


def removable(bundle):
    summary = json.loads((bundle / 'summary.json').read_text())
    lock = json.loads((bundle / 'suite.lock.json').read_text())
    if summary.get('success') is not True or summary['version'] != lock['version']:
        raise ValueError('Successful assembled bundle required')
    build = lock['build']
    # The published DSL rebuild downloads this original artifact by name.
    base = f"marketforge-python-{build['linux_runner']}-{build['tool_python']}-base"
    # Keep installers and validation reports directly downloadable for acceptance.
    return {name for name in summary['cells']
            if name != base and (name.startswith('marketforge-python-')
                                 or name.startswith('marketforge-cpp-'))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    args = parser.parse_args()
    names = removable(args.bundle)
    repo, run = os.environ['GITHUB_REPOSITORY'], os.environ['GITHUB_RUN_ID']
    endpoint = f'repos/{repo}/actions/runs/{run}/artifacts'
    pages = json.loads(subprocess.check_output(
        ['gh', 'api', '--paginate', '--slurp', endpoint], text=True))
    artifacts = [a for page in pages for a in page['artifacts']]
    total = sum(a['size_in_bytes'] for a in artifacts)
    removed = 0
    lines = ['## Actions artifact storage', '', '| Artifact | MiB | Action |', '|---|---:|---|']
    for artifact in artifacts:
        name, size = artifact['name'], artifact['size_in_bytes']
        status = 'retained'
        if name in names and not artifact['expired']:
            result = subprocess.run(['gh', 'api', '--method', 'DELETE',
                                     f"repos/{repo}/actions/artifacts/{artifact['id']}"])
            status = 'deleted' if result.returncode == 0 else 'delete failed'
            if result.returncode == 0:
                removed += size
        lines.append(f'| {name} | {size / 1048576:.2f} | {status} |')
    lines += ['', f'Before cleanup: {total / 1048576:.2f} MiB; deleted: {removed / 1048576:.2f} MiB.']
    report = '\n'.join(lines) + '\n'
    print(report)
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as stream:
        stream.write(report)


if __name__ == '__main__':
    main()
