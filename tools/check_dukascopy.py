#!/usr/bin/env python3
"""Offline qualification using the installed Common wheel and private Node.

The real bundled CLI is probed separately with --help; this script exercises
Common's actual child process, wire-format parsing and persistence using a
local JavaScript fixture, not a provider request or a mocked subprocess.
"""
import argparse
from contextlib import closing
from datetime import date, datetime, timezone
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tempfile
from unittest.mock import patch


DAY=date(2025,1,7)
STAMP=int(datetime(2025,1,7,12,tzinfo=timezone.utc).timestamp()*1000)
ROWS=[[STAMP,1.0351,1.0350,3,1],[STAMP+30000,1.0352,1.0351,4,2]]
MARKER='marketforge-environment.json'


def require(condition,message):
    if not condition:raise RuntimeError(message)


def qualify(root,package,expected_version):
    from importlib.metadata import version
    import pyarrow.parquet as pq
    from mt5_trading_common.market.ticks import TickDownloadRequest
    from mt5_trading_common.market.ticks.dukascopy import DukascopyTickDownloader,DukascopyNodeError
    from mt5_trading_common.market.ticks.dukascopy.runtime import command_prefix,PrivateRuntimeError
    from mt5_trading_common.paths import ProjectPaths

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
    # Test the supported failure modes without changing the installed program.
    for args in ((package,'foreign-npx'),('dukascopy-node@0.0.0','npx')):
        try:command_prefix(*args)
        except PrivateRuntimeError:pass
        else:raise RuntimeError('Common accepted foreign runtime configuration')

    with tempfile.TemporaryDirectory(prefix='MarketForge Dukascopy ü ') as name:
        temp=Path(name);shadow=temp/'program ü'
        fixture_node=shadow/'runtime/node'/node.name
        fixture_node.parent.mkdir(parents=True)
        module=shadow/'runtime/dukascopy/node_modules/dukascopy-node'
        module.mkdir(parents=True)
        entry='fixture.cjs';fixture=module/entry
        fixture.write_text('process.exit(99);',encoding='utf-8') # present for the missing-Node probe
        exact_version=package.rsplit('@',1)[1]
        (module/'package.json').write_text(json.dumps({'name':'dukascopy-node','version':exact_version,'bin':{'dukascopy-node':entry}}),encoding='utf-8')
        (shadow/'runtime/dukascopy/runtime.json').write_text(json.dumps({'package':package,'entry':'node_modules/dukascopy-node/'+entry}),encoding='utf-8')
        raw=temp/'Dukascopy data ü'
        request=TickDownloadRequest(symbols=('EURUSD',),start_year=DAY.year,end_year=DAY.year,
                                    start_date=DAY,end_date=DAY,out_dir=raw)
        downloader=DukascopyTickDownloader(ProjectPaths(temp),node_package=package,timeout=30)
        # An empty PATH and deliberately invalid NODE_OPTIONS prove that
        # managed resolution cannot rely on system Node/npm or injection.
        empty_path=temp/'empty path';empty_path.mkdir()
        with patch.dict(os.environ,{'MARKETFORGE_INSTALL_ROOT':str(shadow),'PATH':str(empty_path),
                                   'NODE_OPTIONS':'--marketforge-invalid-option','NPM_CONFIG_REGISTRY':'http://127.0.0.1:1'}):
            try:downloader._run_node('eurusd',datetime.combine(DAY,datetime.min.time(),timezone.utc),temp)
            except DukascopyNodeError as exc:
                require('Bundled Node executable or Dukascopy CLI is missing' in str(exc),'Missing Node did not fail as private runtime')
            else:raise RuntimeError('Missing private Node was accepted')
            # Keep the actual binary, but replace only the remote-provider CLI
            # with a deterministic local fixture in an isolated shadow root.
            shutil.copy2(node,fixture_node)
            counter=temp/'calls.txt'
            fixture.write_text(
                'const fs=require("node:fs"),path=require("node:path");\n'
                'const a=process.argv.slice(2),get=k=>a[a.indexOf(k)+1];\n'
                'if(Object.keys(process.env).some(k=>/^(NODE_|NPM_)/i.test(k)))process.exit(41);\n'
                'if(get("--instrument")!=="eurusd"||get("--date-from")!=="2025-01-07"||'
                'get("--date-to")!=="2025-01-08"||get("--timeframe")!=="tick"||'
                'get("--format")!=="array"||get("--volume-units")!=="units"||'
                'get("--utc-offset")!=="0"||!a.includes("--volumes")||!a.includes("--flats")||'
                'get("--file-name")!=="ticks"||path.resolve(process.cwd())!==path.resolve(get("--directory")))process.exit(42);\n'
                'fs.appendFileSync('+json.dumps(str(counter))+',"called\\n");\n'
                'fs.writeFileSync(path.join(get("--directory"),"ticks.json"),JSON.stringify('+json.dumps(ROWS)+'));\n',
                encoding='utf-8')
            downloader.download(request)
            tick=raw/'EURUSD'/str(DAY.year)/(DAY.strftime('%m.%d')+'.parquet')
            require(tick.is_file(),'Private child process did not produce Parquet')
            data=pq.read_table(tick).to_pydict()
            require(data['timestamp']==[row[0] for row in ROWS],'Incorrect tick timestamps')
            for key,idx in (('askPrice',1),('bidPrice',2),('askVolume',3),('bidVolume',4)):
                require(all(abs(float(a)-b)<1e-8 for a,b in zip(data[key],[r[idx] for r in ROWS],strict=True)),
                        'Incorrect tick '+key)
            with closing(sqlite3.connect(raw/'coverage.sqlite')) as db:
                coverage=db.execute('SELECT source,symbol,day,status,tick_count,first_tick_ms,last_tick_ms FROM coverage').fetchall()
            require(coverage==[('dukascopy','EURUSD',DAY.isoformat(),'complete',len(ROWS),ROWS[0][0],ROWS[-1][0])],
                    'Private downloader did not record complete coverage')
            before=tick.read_bytes()
            downloader.download(request)
            require(counter.read_text(encoding='utf-8')=='called\n' and tick.read_bytes()==before,
                    'Completed day was downloaded again')
            # A missing entry point also fails closed; the installed runtime
            # and existing data have not been touched.
            fixture.write_text("process.exit(17);",encoding="utf-8")
            try:downloader._run_node('eurusd',datetime.combine(DAY,datetime.min.time(),timezone.utc),temp)
            except DukascopyNodeError as exc:
                require("exit=17" in str(exc),"Wrong private process failure")
            else:raise RuntimeError("Private child failure was accepted")
            fixture.unlink()
            try:downloader._run_node('eurusd',datetime.combine(DAY,datetime.min.time(),timezone.utc),temp)
            except DukascopyNodeError as exc:
                require('Incomplete private Dukascopy runtime' in str(exc),'Missing CLI did not fail as private runtime')
            else:raise RuntimeError('Missing private CLI was accepted')
    return {'package':package,'common_version':expected_version,'marker_resolution':True,
            'foreign_configuration_rejected':True,'missing_node_rejected':True,
            'missing_cli_rejected':True,'child_failure_rejected':True,'isolated_child':True,'parquet_ticks':len(ROWS),'coverage_complete':True,'repeat_skipped':True,
            'provider':'offline-js-fixture'}


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',required=True,type=Path)
    parser.add_argument('--package',required=True)
    parser.add_argument('--version',required=True)
    args=parser.parse_args()
    print('[DUKASCOPY_COMMON] '+json.dumps(qualify(args.root,args.package,args.version),sort_keys=True),flush=True)


if __name__=='__main__':main()
