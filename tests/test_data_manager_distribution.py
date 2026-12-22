"""DM7 distribution contract: version-aware launchers, desktop registration, evidence."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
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
                pack.build_deb(lock,payload,output,config)
                installed=output/'deb-inspection'
                desktop=installed/'usr/share/applications/marketforge-data-manager.desktop'
                launcher=installed/'usr/bin/mt5-data-manager'
                self.assertEqual(desktop.is_file(),manager)
                self.assertEqual(os.access(launcher,os.X_OK),manager)
                if manager:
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
                    self.assertIn('python-env.txt',text)
                    self.assertIn('Scripts\\mt5-data-manager.exe',text)
                nsi=(output/'nsis/installer.nsi').read_text()
                self.assertIn('!ifdef MF_DATA_MANAGER',nsi)
                self.assertIn('Data Manager.lnk" "$INSTDIR\\bin\\mt5-data-manager.cmd"',nsi)
                self.assertIn('Delete "$SMPROGRAMS\\MarketForge ${MF_VERSION}\\Data Manager.lnk"',nsi)

    def test_installed_gui_check_requires_platform_inventory_and_records(self):
        report={'platform':'windows','style':'windows11','window':'shown',
                'ticks':2,'candles':2,'inventory':True}
        mf.verify_data_manager_gui(report,'windows')
        for field,value in (('platform','offscreen'),('style','fusion'),('window','hidden'),
                            ('ticks',0),('candles',0),('inventory',False)):
            with self.subTest(field=field), self.assertRaises(ValueError):
                mf.verify_data_manager_gui({**report,field:value},'windows')
        mf.verify_data_manager_gui({**report,'platform':'xcb','style':'fusion'},'linux')

    def test_qualification_runs_in_installed_interpreter_and_real_platform(self):
        for windows in (False,True):
            report={'platform':'windows' if windows else 'xcb',
                    'style':'windowsvista' if windows else 'fusion','window':'shown',
                    'ticks':2,'candles':2,'inventory':True}
            class Fixture:
                env={'QT_QPA_PLATFORM':'offscreen'}
                evidence={}
                checked={}
                def command(self,args,**kwargs):
                    self.args,self.kwargs=args,kwargs
                    return 'Qt diagnostic\n[DATA_MANAGER_GUI] '+json.dumps(report)+'\n'
            fixture=Fixture()
            fixture.windows=windows
            check.Verification.data_manager_gui(fixture,Path('installed python'),{'python_version':'1.2.0'})
            self.assertTrue(fixture.checked['data_manager_gui'])
            self.assertEqual(fixture.kwargs['env']['QT_QPA_PLATFORM'],report['platform'])
            self.assertIn(Path('installed python'),fixture.args)
            self.assertIn('-I',fixture.args)
            self.assertEqual(fixture.args[0]=='xvfb-run',not windows)
            self.assertEqual(fixture.evidence['data_manager_gui'],report)


if __name__=='__main__':unittest.main()
