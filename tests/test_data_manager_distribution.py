"""Data Manager distribution: version-aware launchers, icons, registration and evidence."""
from collections import Counter
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

pack=load('package_suite',ROOT/'tools/package_suite.py')
mf=pack.mf
check=load('installation_check',ROOT/'tools/check_installation.py')


class DataManagerDistributionTests(unittest.TestCase):
    SVG = b'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 512 512"/>\n'

    def wheel(self,payload,config,svg=SVG):
        folder=payload/'python/wheels';folder.mkdir(parents=True,exist_ok=True)
        filename='mt5_trading_common-1.2.0-py3-none-any.whl'
        config['wheels']=[{'component':'common_py','name':'mt5-trading-common','file':filename}]
        with zipfile.ZipFile(folder/filename,'w') as archive:
            if svg is not None:archive.writestr(pack.DATA_MANAGER_SVG_MEMBER,svg)

    def test_windows_ico_sizes(self):
        blob=pack.WINDOWS_ICON.read_bytes()
        self.assertRegex(pack.WINDOWS_ICON.with_suffix('.svg.sha256').read_text().strip(),
                         r'^[0-9a-f]{64}$')
        self.assertEqual(struct.unpack_from('<HHH',blob),(0,1,7))
        offset=6+16*7
        for i,size in enumerate((16,24,32,48,64,128,256)):
            w,h,colors,reserved,planes,bits,length,start=struct.unpack_from('<BBBBHHII',blob,6+i*16)
            self.assertEqual((w or 256,h or 256,colors,reserved,planes,bits),
                             (size,size,0,0,1,32))
            self.assertEqual(start,offset)
            png=blob[start:start+length]
            self.assertEqual(len(png),length)
            self.assertEqual(png[:8],b'\x89PNG\r\n\x1a\n')
            self.assertEqual(struct.unpack_from('>II',png,16),(size,size))
            self.assertEqual(png[25],6)  # RGBA
            offset=start+length
        self.assertEqual(offset,len(blob))

    def test_missing_or_changed_wheel_icon_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            payload=Path(d);_,config=self.config()
            self.wheel(payload,config,None)
            for platform in ('linux','windows'):
                with self.assertRaisesRegex(ValueError,'unique Data Manager SVG'):
                    pack.stage_data_manager_icon(payload,config,platform)
            self.wheel(payload,config)
            with self.assertRaisesRegex(ValueError,'regenerate Windows ICO'):
                pack.stage_data_manager_icon(payload,config,'windows')
            self.assertFalse((payload/pack.DATA_MANAGER_ICO).exists())
            config['entry_points']['mt5-data-manager']='foreign-package'
            with self.assertRaisesRegex(ValueError,'Common-Python'):
                pack.stage_data_manager_icon(payload,config,'linux')

    def test_synthetic_ticks_satisfy_minimum_per_candle(self):
        fixture = load('data_manager_fixture', ROOT/'tools/check_data_manager.py')
        records = fixture.synthetic_ticks()
        times = records['timestamp']
        self.assertEqual(len(times), fixture.FIXTURE_TICKS)
        self.assertEqual(times, sorted(set(times)))
        buckets = Counter(ts // 60000 for ts in times)
        self.assertEqual(len(buckets), fixture.FIXTURE_CANDLES)
        self.assertEqual(list(buckets.values()), [2, 2])
        for bid, ask in zip(records['bidPrice'], records['askPrice'], strict=True):
            self.assertGreater(bid, 0)
            self.assertAlmostEqual(ask - bid, 0.0001)


    def test_node_wire_order_and_record_validation_rejects_price_loss(self):
        fixture = load('data_manager_records', ROOT/'tools/check_data_manager.py')
        records = fixture.synthetic_ticks()
        rows = fixture.node_rows(records)
        self.assertEqual(rows[0], (records['timestamp'][0], 1.0351, 1.0350, 3., 1.))
        ticks = [dict(time_msc=ts, bid=bid, ask=ask, bid_volume=bv, ask_volume=av)
                 for ts, ask, bid, av, bv in rows]
        candles = [
            dict(time_msc=fixture.FIXTURE_START_MS, tick_count=2, volume=3.,
                 bid_open=1.0350, bid_high=1.0351, bid_low=1.0350, bid_close=1.0351,
                 ask_open=1.0351, ask_high=1.0352, ask_low=1.0351, ask_close=1.0352),
            dict(time_msc=fixture.FIXTURE_START_MS+60000, tick_count=2, volume=3.,
                 bid_open=1.0352, bid_high=1.0352, bid_low=1.0351, bid_close=1.0351,
                 ask_open=1.0353, ask_high=1.0353, ask_low=1.0352, ask_close=1.0352),
        ]
        fixture.verify_records(ticks, candles, records)
        with self.assertRaisesRegex(RuntimeError, 'Wrong stored bid'):
            fixture.verify_records([{**ticks[0], 'bid': 1.0}, *ticks[1:]], candles, records)
        with self.assertRaisesRegex(RuntimeError, 'Wrong ask high'):
            fixture.verify_records(ticks, [{**candles[0], 'ask_high': 1.0}, candles[1]], records)
        with self.assertRaisesRegex(RuntimeError, 'Wrong candle volume'):
            fixture.verify_records(ticks, [{**candles[0], 'volume': 0.}, candles[1]], records)
        with self.assertRaisesRegex(RuntimeError, 'Wrong candle tick counts'):
            fixture.verify_records(ticks, [{**candles[0], 'tick_count': 1}, candles[1]], records)

    def test_native_replay_requires_same_store_and_all_ticks_and_bars(self):
        fixture = load('data_manager_replay', ROOT/'tools/check_data_manager.py')
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            store = root/'MarketData'
            inputs = {'effective': {'data': {'root_dir': str(root), 'market_data_dir': str(store),
                                              'market_data_source': 'dukascopy'}}}
            report = {'status': 'completed', 'exit_code': 0}
            log = 'Ticks processed          : 4\nBars processed           : 2\n'
            self.assertEqual(fixture.verify_replay(log, report, inputs, root, store),
                             {'status': 'completed', 'ticks': 4, 'bars': 2})
            for broken in (log.replace(': 4', ': 0'), log.replace(': 2', ': 1'), log+log):
                with self.assertRaisesRegex(RuntimeError, r'Wrong C\+\+ replay'):
                    fixture.verify_replay(broken, report, inputs, root, store)
            with self.assertRaisesRegex(RuntimeError, 'did not complete'):
                fixture.verify_replay(log, {**report, 'status': 'failed'}, inputs, root, store)
            with self.assertRaisesRegex(RuntimeError, 'wrong data root/provider'):
                fixture.verify_replay(log, report, inputs, root, root/'other')

    def config(self,manager=True):
        lock=mf.read(ROOT/'suite.json')
        config={'runtime_layout':mf.MANAGED_LAYOUT,'version':lock['version'],
                'lock_digest':'b'*64,'supported_versions':['3.12'],
                'entry_points':{'mt5-data-manager':'mt5-trading-common'} if manager else {}}
        return lock,config

    @unittest.skipUnless(sys.platform=='linux' and shutil.which('dpkg-deb'),'DEB tooling required')
    def test_real_deb_registers_manager_only_if_exported(self):
        for manager in (False,True):
            with self.subTest(manager=manager), tempfile.TemporaryDirectory() as d:
                output=Path(d)/'result';(output/'dist').mkdir(parents=True)
                payload=Path(d)/'payload';(payload/'bin').mkdir(parents=True)
                (payload/'python').mkdir()
                lock,config=self.config(manager)
                for name in ('mt5sim-gui','mt5sim-cpp','mt5-inference-cli'):
                    binary=payload/'bin'/name;binary.write_text('#!/bin/sh\nexit 0\n');binary.chmod(0o755)
                pack.launchers(payload,config,'linux')
                if manager:self.wheel(payload,config)
                pack.stage_data_manager_icon(payload,config,'linux')
                pack.build_deb(lock,payload,output,config)
                installed=output/'deb-inspection'
                desktop=installed/'usr/share/applications/marketforge-data-manager.desktop'
                launcher=installed/'usr/bin/mt5-data-manager'
                self.assertEqual(desktop.is_file(),manager)
                self.assertEqual(os.access(launcher,os.X_OK),manager)
                icon=installed/'usr/share/icons/hicolor/scalable/apps/marketforge-data-manager.svg'
                self.assertEqual(icon.is_file(),manager)
                self.assertEqual((payload/pack.DATA_MANAGER_SVG).is_file(),manager)
                if manager:
                    self.assertEqual(icon.read_bytes(),self.SVG)
                    self.assertIn('Icon=marketforge-data-manager',desktop.read_text())
                    self.assertIn('Exec=mt5-data-manager',desktop.read_text())
                    self.assertIn('Terminal=false',desktop.read_text())
                    self.assertTrue(launcher.is_symlink())
                    self.assertIn("run 'mt5-data-manager'",launcher.read_text())

    def test_windows_shortcut_enabled_only_for_exported_command(self):
        # Exercise NSIS build input generation without requiring the compiler;
        # the actual Windows installer integration is tested on its runner.
        for manager in (False,True):
            with self.subTest(manager=manager), tempfile.TemporaryDirectory() as d:
                output=Path(d)/'result';(output/'dist').mkdir(parents=True)
                payload=Path(d)/'payload';(payload/'bin').mkdir(parents=True)
                lock,config=self.config(manager)
                pack.launchers(payload,config,'windows')
                if manager:
                    self.wheel(payload,config,self.SVG.replace(b'\n',b'\r\n'))
                    (payload/'bin'/pack.DATA_MANAGER_GUI_LAUNCHER).write_bytes(b'MZfixture')
                    (payload/'bin/mt5-data-manager.exe').write_bytes(b'MZconsole-fixture')
                # Synthetic fixture SVG has its own digest; the production ICO
                # is exercised separately for structure and source mismatch.
                ico=Path(d)/'fixture.ico'
                shutil.copy2(pack.WINDOWS_ICON,ico)
                ico.with_suffix('.svg.sha256').write_text(hashlib.sha256(self.SVG).hexdigest())
                with patch.object(pack,'WINDOWS_ICON',ico):
                    pack.stage_data_manager_icon(payload,config,'windows')
                self.assertEqual((payload/pack.DATA_MANAGER_ICO).is_file(),manager)
                if manager:self.assertEqual((payload/pack.DATA_MANAGER_ICO).read_bytes(),ico.read_bytes())
                def fake_compile(args,**kwargs):
                    (output/'dist'/mf.installer_name(lock['version'],'windows')).write_bytes(b'MZ')
                with patch.object(pack.shutil,'which',return_value='makensis'), \
                        patch.object(pack.subprocess,'run',side_effect=fake_compile):
                    pack.build_windows(lock,payload,output)
                definitions=(output/'nsis/build.nsh').read_text()
                self.assertEqual('!define MF_DATA_MANAGER' in definitions,manager)
                self.assertEqual((payload/'bin/mt5-data-manager.cmd').exists(),manager)
                if manager:
                    text=(payload/'bin/mt5-data-manager.cmd').read_text()
                    self.assertNotIn('python-env.txt',text)
                    self.assertIn('"%~dp0mt5-data-manager.exe" %*',text)
                nsi=(output/'nsis/installer.nsi').read_text()
                self.assertIn('!include "installer-preflight.nsh"',nsi)
                self.assertEqual((output/'nsis/installer-preflight.nsh').read_bytes(),
                                 (ROOT/'packaging/windows/installer-preflight.nsh').read_bytes())
                self.assertIn('!ifdef MF_DATA_MANAGER',nsi)
                shortcut=next(line for line in nsi.splitlines() if 'CreateShortCut ' in line and 'Data Manager.lnk' in line)
                self.assertIn(r'"$INSTDIR\share\icons\marketforge-data-manager.ico" 0',shortcut)
                uninstall=(output/'nsis/uninstall-files.nsh').read_text()
                self.assertEqual(r'Delete "$INSTDIR\share\icons\marketforge-data-manager.ico"' in uninstall,manager)
                self.assertIn('Data Manager.lnk" "$INSTDIR\\bin\\marketforge-data-manager-gui.exe"',nsi)
                self.assertEqual(r'Delete "$INSTDIR\bin\marketforge-data-manager-gui.exe"' in uninstall,manager)
                self.assertEqual(r'Delete "$INSTDIR\bin\mt5-data-manager.exe"' in uninstall,manager)
                self.assertIn('Delete "$SMPROGRAMS\\MarketForge ${MF_VERSION}\\Data Manager.lnk"',nsi)

    def test_installed_gui_check_requires_platform_inventory_and_records(self):
        report={'platform':'windows','style':'windows11','window':'shown',
                'ticks':4,'candles':2,'inventory':True,'icon':True,
                'decimal_separator':',','json_parquet':True,'ohlc':True,'metadata_preserved':True,
                'repeat_sync':True,'native_replay':{'status':'completed','ticks':4,'bars':2}}
        mf.verify_data_manager_gui(report,'windows')
        for field,value in (('platform','offscreen'),('style','fusion'),('window','hidden'),
                            ('ticks',0),('ticks',2),('candles',0),('inventory',False),('icon',False),
                            ('decimal_separator','.'),('json_parquet',False),('ohlc',False),
                            ('metadata_preserved',False),('repeat_sync',False),
                            ('native_replay',{'status':'completed','ticks':4,'bars':1})):
            with self.subTest(field=field), self.assertRaises(ValueError):
                mf.verify_data_manager_gui({**report,field:value},'windows')
        mf.verify_data_manager_gui({**report,'platform':'xcb','style':'fusion'},'linux')

    def test_qualification_runs_in_installed_interpreter_and_real_platform(self):
        for windows in (False,True):
            report={'platform':'windows' if windows else 'xcb',
                    'style':'windowsvista' if windows else 'fusion','window':'shown',
                    'ticks':4,'candles':2,'inventory':True,'icon':True,
                'decimal_separator':',','json_parquet':True,'ohlc':True,'metadata_preserved':True,
                'repeat_sync':True,'native_replay':{'status':'completed','ticks':4,'bars':2}}
            class Fixture:
                env={'QT_QPA_PLATFORM':'offscreen'}
                evidence={}
                checked={}
                def command(self,args,**kwargs):
                    self.args,self.kwargs=args,kwargs
                    return 'Qt diagnostic\n[DATA_MANAGER_GUI] '+json.dumps(report)+'\n'
            fixture=Fixture()
            fixture.windows=windows
            fixture.managed_user=Path('user')
            root=Path('installed program')
            check.Verification.data_manager_gui(fixture,Path('installed python'),{'python_version':'1.2.0'},root)
            self.assertIn(root/'bin'/('mt5sim-cpp.exe' if windows else 'mt5sim-cpp'),fixture.args)
            self.assertIn((fixture.managed_user/'Experts'/'demo_ea.dll' if windows else root/'bin/eas/demo_ea.so'),fixture.args)
            self.assertTrue(fixture.checked['data_manager_gui'])
            self.assertEqual(fixture.kwargs['env']['QT_QPA_PLATFORM'],report['platform'])
            self.assertIn(Path('installed python'),fixture.args)
            self.assertIn('-I',fixture.args)
            self.assertEqual(fixture.args[0]=='xvfb-run',not windows)
            self.assertEqual(fixture.evidence['data_manager_gui'],report)


if __name__=='__main__':unittest.main()
