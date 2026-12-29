#!/usr/bin/env python3
"""Fetch all installed Python qualification recipes before executing the installer."""
import argparse
import os
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parent))
import marketforge as mf
import fetch_data_manager_qualification as manager
import fetch_dukascopy_qualification as dukascopy

ROOT=Path(__file__).resolve().parents[1]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock',type=Path,default=ROOT/'.marketforge/lock.json')
    args=parser.parse_args()
    lock=mf.validate(mf.read(args.lock),locked=True)
    repository=os.environ.get('GITHUB_REPOSITORY','')
    # One process is intentional: a failed first fetch must not be masked by a
    # successful second command on Windows PowerShell runners.
    dukascopy.fetch(lock,ROOT/'.marketforge/dukascopy-qualification.py',repository)
    manager.fetch(lock,ROOT/'.marketforge/data-manager-qualification.py',repository)


if __name__=='__main__':main()
