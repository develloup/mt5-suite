#!/usr/bin/env python3
"""Fetch the Data Manager qualification recipe from the frozen source commit."""
import argparse
import os
from pathlib import Path
import sys
import tomllib

sys.path.insert(0, str(Path(__file__).resolve().parent))
import marketforge as mf
from qualification_source import fetch_blob, fetch_source

ROOT = Path(__file__).resolve().parents[1]


def fetch(lock, output, suite_repository, *, loader=mf.gh_json):
    if lock['build'].get('data_manager_qualification_source') == 'component':
        source = mf.data_manager_component_test_identity(lock)
    else:
        # Old releases may predate the Data Manager entirely. Inspect the
        # locked static entry-point declaration, not a current checkout. If the
        # installed wheel unexpectedly exports the CLI without a pinned recipe,
        # the installation check still fails closed.
        entry=lock['components']['common_py']
        data,_=fetch_blob(entry['repository'],entry['commit'],'pyproject.toml',loader=loader)
        project=tomllib.loads(data.decode('utf-8'))['project']
        if 'mt5-data-manager' not in project.get('scripts',{}):
            Path(output).unlink(missing_ok=True)
            return False
        # Historical locks use the original recipe, never current component code.
        source = {'repository': suite_repository, 'commit': lock['suite_commit'],
                  'path': 'tools/check_data_manager.py'}
    return fetch_source(**source, output=output, loader=loader)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock', type=Path, default=ROOT/'.marketforge/lock.json')
    parser.add_argument('--output', type=Path, default=ROOT/'.marketforge/data-manager-qualification.py')
    args = parser.parse_args()
    fetch(mf.validate(mf.read(args.lock), locked=True), args.output, os.environ.get('GITHUB_REPOSITORY', ''))


if __name__ == '__main__':
    main()
