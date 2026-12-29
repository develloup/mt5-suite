#!/usr/bin/env python3
"""Fetch only the qualification source pinned by the verified release lock.

Run before executing installed programs, with a read-only component token.
No test source is installed into the production package or Python venv.
"""
import argparse
import os
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import marketforge as mf
from qualification_source import fetch_source

ROOT=Path(__file__).resolve().parents[1]
COMPONENT_TEST=mf.DUKASCOPY_COMPONENT_TEST
LEGACY_TEST='tools/check_dukascopy.py'


def fetch(lock, output, suite_repository, *, loader=mf.gh_json):
    if not mf.dukascopy_record(lock):
        return False
    if lock['build'].get('dukascopy_qualification_source') in mf.DUKASCOPY_COMPONENT_POLICIES:
        entry=lock['components']['common_py']
        repository,commit,path=entry['repository'],entry['commit'],COMPONENT_TEST
    else:
        repository,commit,path=suite_repository,lock['suite_commit'],LEGACY_TEST
    return fetch_source(repository,commit,path,output,loader=loader)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock',type=Path,default=ROOT/'.marketforge/lock.json')
    parser.add_argument('--output',type=Path,default=ROOT/'.marketforge/dukascopy-qualification.py')
    args=parser.parse_args()
    fetch(mf.validate(mf.read(args.lock),locked=True),args.output,os.environ.get('GITHUB_REPOSITORY',''))


if __name__=='__main__':main()
