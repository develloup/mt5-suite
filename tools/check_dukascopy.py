#!/usr/bin/env python3
"""Installation integration: Common's installed wheel resolves private Node/CLI."""
import argparse
import json
import os
from pathlib import Path
import sys

MARKER='marketforge-environment.json'


def require(condition,message):
    if not condition:raise RuntimeError(message)


def qualify(root,package,expected_version):
    from importlib.metadata import version
    from mt5_trading_common.market.ticks.dukascopy.runtime import command_prefix

    require(version('mt5-trading-common')==expected_version,'Wrong installed Common version')
    require(Path(sys.prefix).resolve()!=Path(sys.base_prefix).resolve(),'Expected installed venv')
    require('MARKETFORGE_INSTALL_ROOT' not in os.environ,'Probe must exercise the venv marker')
    root=root.resolve()
    marker=json.loads((Path(sys.prefix)/MARKER).read_text(encoding='utf-8'))
    require(Path(marker['installation_root']).resolve()==root,'Wrong installation root in venv marker')
    node=root/'runtime/node'/('node.exe' if os.name=='nt' else 'node')
    cli=root/'runtime/dukascopy'/json.loads((root/'runtime/dukascopy/runtime.json').read_text(encoding='utf-8'))['entry']
    prefix,private=command_prefix(package,'npx')
    require(private and list(map(Path,prefix))==[node,cli.resolve()],'Common did not resolve installed Node/CLI')
    return {'package':package,'common_version':expected_version,'marker_resolution':True}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',required=True,type=Path)
    parser.add_argument('--package',required=True)
    parser.add_argument('--version',required=True)
    args=parser.parse_args()
    print('[DUKASCOPY_COMMON] '+json.dumps(qualify(args.root,args.package,args.version),sort_keys=True),flush=True)


if __name__=='__main__':main()
