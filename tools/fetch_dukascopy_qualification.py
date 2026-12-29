#!/usr/bin/env python3
"""Fetch only the qualification source pinned by the verified release lock.

Run before executing installed programs, with a read-only component token.
No test source is installed into the production package or Python venv.
"""
import argparse
import base64
import hashlib
import os
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import marketforge as mf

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
    if not mf.SHA.fullmatch(commit):
        raise ValueError('Qualification source requires a pinned commit')
    result=loader([f'repos/{repository}/contents/{path}?ref={commit}'])
    if result.get('type')!='file' or result.get('path')!=path or result.get('encoding')!='base64':
        raise ValueError('Invalid pinned qualification source')
    data=base64.b64decode(result['content'])
    digest=hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
    if result.get('sha')!=digest:
        raise ValueError('Pinned qualification source blob checksum mismatch')
    output=Path(output)
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_bytes(data)
    print(f'Qualification source: {repository}@{commit}:{path} ({digest})',flush=True)
    return True


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock',type=Path,default=ROOT/'.marketforge/lock.json')
    parser.add_argument('--output',type=Path,default=ROOT/'.marketforge/dukascopy-qualification.py')
    args=parser.parse_args()
    fetch(mf.validate(mf.read(args.lock),locked=True),args.output,os.environ.get('GITHUB_REPOSITORY',''))


if __name__=='__main__':main()
