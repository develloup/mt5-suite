"""P6 native GUI and activated terminal contracts."""
import importlib.util
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
import venv
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

package=load('package_suite',ROOT/'tools/package_suite.py')
bootstrap=load('bootstrap',ROOT/'packaging/python/setup.py')
check=load('installation_check',ROOT/'tools/check_installation.py')
qt=package.qt
mf=package.mf

class LauncherTests(unittest.TestCase):
    def config(self,root):
        lock=mf.freeze(mf.read(ROOT/'suite.json'),'a'*40,lambda *_:'b'*40)
        config={'runtime_layout':mf.MANAGED_LAYOUT,'version':lock['version'],'lock_digest':mf.digest(lock),
                'supported_versions':[f'{sys.version_info.major}.{sys.version_info.minor}'],'entry_points':{}}
        mf.write(root/'suite.lock.json',lock)
        mf.write(root/'python/distribution.json',config)
        shutil.copy2(ROOT/'packaging/python/setup.py',root/'python/setup.py')
        return config

    def test_native_gui_validation_rejects_console_and_missing_style(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);binary=root/'bin/mt5sim-gui.exe';binary.parent.mkdir()
            pe=bytearray(158);pe[:2]=b'MZ';struct.pack_into('<I',pe,60,64)
            pe[64:68]=b'PE\0\0';struct.pack_into('<H',pe,88,0x20b)
            struct.pack_into('<H',pe,156,3);binary.write_bytes(pe)
            with self.assertRaisesRegex(ValueError,'GUI subsystem'):qt.verify_windows_gui(root)
            struct.pack_into('<H',pe,156,2);binary.write_bytes(pe)
            with self.assertRaisesRegex(ValueError,'style plugin missing'):qt.verify_windows_gui(root)
            style=root/'bin/plugins/styles/qmodernwindowsstyle.dll';style.parent.mkdir(parents=True);style.touch()
            qt.verify_windows_gui(root)
            self.assertEqual(qt.verify_gui_probe('platform=windows\nstyle=windows11\nwindow=shown',True)['style'],'windows11')
            with self.assertRaisesRegex(ValueError,'native Windows style'):qt.verify_gui_probe('platform=windows\nstyle=fusion\nwindow=shown',True)
            with self.assertRaisesRegex(ValueError,'did not show'):qt.verify_gui_probe('platform=offscreen\nstyle=windows11\nwindow=shown',True)

    def test_terminal_requires_ready_matching_environment(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'MARKETFORGE_HOME':d}):
            root=Path(d)/'installed';config=self.config(root)
            with self.assertRaisesRegex(ValueError,'not configured'):bootstrap.terminal(root,config,True)
            target=bootstrap.venv_root(config)/'test';target.mkdir(parents=True)
            ptr=bootstrap.pointer(config);ptr.parent.mkdir(parents=True);ptr.write_text(str(target))
            mf.write(target/'marketforge-environment.json',{'version':config['version'],'lock_digest':'wrong'})
            with self.assertRaisesRegex(ValueError,'another Suite baseline'):bootstrap.terminal(root,config,True)

    def test_real_activated_terminal_and_no_developer_path_changes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'installed package ü';config=self.config(root)
            package.launchers(root,config,'windows' if os.name=='nt' else 'linux')
            user=Path(d)/'User data ü'
            development=Path(d)/'dev';development.mkdir()
            env={'MARKETFORGE_HOME':str(user),'MT5_ROOT':str(development),'MT5_PROJECTS':str(development),
                 'VIRTUAL_ENV':str(development),'PYTHONPATH':str(development)}
            with patch.dict(os.environ,env):
                target=bootstrap.venv_root(config)/'test'
                venv.EnvBuilder(with_pip=False).create(target)
                ptr=bootstrap.pointer(config);ptr.parent.mkdir(parents=True);ptr.write_text(str(target),encoding='utf-8')
                mf.write(target/'marketforge-environment.json',{'version':config['version'],'lock_digest':config['lock_digest']})
                if os.name=='nt':
                    shutil.copy2(ROOT/'packaging/windows/python.ps1',root/'python/python.ps1')
                    # Preserve cmd.exe quoting: subprocess must receive a raw
                    # command line, not a list converted with CRT quoting.
                    args=check.cmd_command(os.environ['ComSpec'],
                                           root/'bin/marketforge-terminal.cmd','-Check')
                    # Also exercise direct invocation without an explicit root.
                    direct=[str(Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'),
                            '-NoProfile','-ExecutionPolicy','Bypass','-File',str(root/'python/python.ps1'),
                            '-Mode','Terminal','-Python',sys.executable,'-Check']
                    direct_data=json.loads(subprocess.check_output(direct,text=True,encoding='utf-8'))
                    self.assertEqual(Path(direct_data['prefix']).resolve(),target.resolve())
                else:
                    shim=Path(d)/'python-bin';shim.mkdir()
                    (shim/('python'+config['supported_versions'][0])).symlink_to(sys.executable)
                    os.environ['PATH']=str(shim)+os.pathsep+os.environ['PATH']
                    args=[str(root/'bin/marketforge-terminal'),'--check']
                result=subprocess.run(args,text=True,encoding='utf-8',errors='replace',
                                      capture_output=True,timeout=120)
                self.assertEqual(result.returncode,0,
                                 f'Command: {args!r}\nstdout: {result.stdout}\nstderr: {result.stderr}')
                data=json.loads(result.stdout)
                for name,path in [('prefix',target),('virtual_env',target),('cwd',user),('root',user),('store',user/'MarketData'),('models',user/'Models')]:
                    self.assertEqual(Path(data[name]).resolve(),path.resolve())
                self.assertTrue(data['isolated'])
                self.assertEqual(os.environ['MT5_ROOT'],str(development))
                with patch.object(bootstrap.subprocess,'call',return_value=0) as call:
                    bootstrap.terminal(root,config)
                    self.assertEqual(call.call_args.kwargs['cwd'],user)
                    self.assertEqual(call.call_args.kwargs['env']['VIRTUAL_ENV'],str(target))
                    self.assertNotIn('PYTHONPATH',call.call_args.kwargs['env'])
                    self.assertNotIn('MT5_PROJECTS',call.call_args.kwargs['env'])
                    self.assertIn('/k' if os.name=='nt' else '--norc',call.call_args.args[0])

    def test_windows_shortcut_is_native_and_terminal_separate(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);config=self.config(root)
            package.launchers(root,config,'windows')
            terminal=(root/'bin/marketforge-terminal.cmd').read_text()
            self.assertIn('-Mode Terminal -Root "%~dp0.." %*',terminal)
            setup=(root/'bin/marketforge-python-setup.cmd').read_text()
            self.assertIn('-Mode Setup -Root "%~dp0.." %*',setup)
            script=(ROOT/'packaging/windows/python.ps1').read_text()
            parameters,body=script.split("$ErrorActionPreference='Stop'",1)
            self.assertNotIn('$PSScriptRoot',parameters)
            self.assertIn('Split-Path -Parent $PSScriptRoot',body)
            self.assertNotIn('-Mode Setup',terminal)
            installer=(ROOT/'packaging/windows/installer.nsi').read_text()
            self.assertIn('Simulator.lnk" "$INSTDIR\\bin\\mt5sim-gui.exe"',installer)
            self.assertIn('MarketForge Terminal.lnk" "$INSTDIR\\bin\\marketforge-terminal.cmd"',installer)
            self.assertIn('/NOPYTHON',installer)
            self.assertIn('UnselectSection ${PythonTools}',installer)

if __name__=='__main__':unittest.main()
