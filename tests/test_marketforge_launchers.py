from component_metadata_fixture import freeze_with_runtime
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
        lock=freeze_with_runtime(mf, mf.read(ROOT/'suite.json'),'a'*40,lambda *_:'b'*40)
        config={'runtime_layout':mf.MANAGED_LAYOUT,'version':lock['version'],'lock_digest':mf.digest(lock),
                'supported_versions':[f'{sys.version_info.major}.{sys.version_info.minor}'],'entry_points':{},
                'dukascopy_node':lock['build']['dukascopy_node']}
        config['workspace_layout']=lock['workspace_layout']
        config['python_environment']=mf.workspace.python_environment_projection(lock)
        mf.write(root/'suite.lock.json',lock)
        mf.write(root/'python/distribution.json',config)
        for name in ('setup.py','workspace_layout.py'):
            shutil.copy2(ROOT/'packaging/python'/name,root/'python'/name)
        shutil.copy2(ROOT/'packaging/python/terminal_probe.py',root/'python/terminal_probe.py')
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
            mf.write(target/'marketforge-environment.json',{'version':config['version'],'lock_digest':config['lock_digest'],
                                                           'installation_root':str(Path(d)/'foreign')})
            with self.assertRaisesRegex(ValueError,'another installation directory'):bootstrap.terminal(root,config,True)

    def test_doctor_is_read_only_and_distinguishes_invalid_environment(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'MARKETFORGE_HOME':d}):
            root=Path(d)/'installed';config=self.config(root)
            ptr=bootstrap.pointer(config)
            report=bootstrap.doctor_report(root,config)
            self.assertEqual(report['status'],'not_configured')
            self.assertFalse(ptr.parent.exists())
            self.assertEqual(Path(report['data_root']),Path(d))
            target=bootstrap.venv_root(config)/'test';target.mkdir(parents=True)
            ptr.parent.mkdir(parents=True);ptr.write_text(str(target),encoding='utf-8')
            report=bootstrap.doctor_report(root,config)
            self.assertEqual(report['status'],'invalid')
            marker=target/'marketforge-environment.json'
            mf.write(marker,{'version':config['version'],'lock_digest':config['lock_digest'],
                             'installation_root':str(root.resolve())})
            self.assertEqual(bootstrap.doctor_report(root,config)['status'],'invalid')
            scripts=target/('Scripts' if os.name=='nt' else 'bin')
            scripts.mkdir();(scripts/('python.exe' if os.name=='nt' else 'python')).touch()
            report=bootstrap.doctor_report(root,config)
            self.assertTrue(report['configured'])
            self.assertEqual(report['status'],'configured')
            self.assertEqual(Path(report['environment']),target)
            self.assertEqual(ptr.read_text(encoding='utf-8'),str(target))
            mf.write(marker,{'version':config['version'],'lock_digest':config['lock_digest'],
                             'installation_root':str(Path(d)/'foreign')})
            self.assertEqual(bootstrap.doctor_report(root,config)['status'],'invalid')

    def test_real_activated_terminal_and_no_developer_path_changes(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'installed package ü';config=self.config(root)
            config['entry_points']={'mt5-download-dukascopy-ticks':'mt5-trading-common'}
            mf.write(root/'python/distribution.json',config)
            package.launchers(root,config,'windows' if os.name=='nt' else 'linux')
            user=Path(d)/'User data ü'
            development=Path(d)/'dev';development.mkdir()
            env={'MARKETFORGE_HOME':str(user),'MT5_ROOT':str(development),'MT5_PROJECTS':str(development),
                 'VIRTUAL_ENV':str(development),'PYTHONPATH':str(development),
                 'CONDA_PREFIX':str(development),'MT5SIM_FILES_ROOT':str(development),
                 'MARKETFORGE_INSTALL_ROOT':str(development),'MARKETFORGE_SDK_ROOT':str(development),
                 'NODE_OPTIONS':'--foreign','NPM_CONFIG_REGISTRY':'foreign','QT_PLUGIN_PATH':str(development),
                 'CMAKE_PREFIX_PATH':str(development)}
            with patch.dict(os.environ,env):
                target=bootstrap.venv_root(config)/'test'
                venv.EnvBuilder(with_pip=False).create(target)
                ptr=bootstrap.pointer(config);ptr.parent.mkdir(parents=True);ptr.write_text(str(target),encoding='utf-8')
                scripts=target/('Scripts' if os.name=='nt' else 'bin')
                command=scripts/('mt5-download-dukascopy-ticks'+('.exe' if os.name=='nt' else ''))
                command.touch();command.chmod(0o755)
                mf.write(target/'marketforge-environment.json',{'version':config['version'],'lock_digest':config['lock_digest'],
                                                               'installation_root':str(root.resolve())})
                # Installed Common fixture; the actual Common wheel is covered by P38c4.
                site_packages=target/('Lib/site-packages' if os.name=='nt' else 'lib/python'+config['supported_versions'][0]+'/site-packages')
                runtime=site_packages/'mt5_trading_common/market/ticks/dukascopy/runtime.py'
                runtime.parent.mkdir(parents=True)
                runtime.write_text('import os\nfrom pathlib import Path\n'
                    'def command_prefix(package, npx):\n'
                    '    root=Path(os.environ["MARKETFORGE_INSTALL_ROOT"])\n'
                    '    return [str(root/"runtime/node"/("node.exe" if os.name=="nt" else "node")), '
                    'str(root/"runtime/dukascopy/node_modules/dukascopy-node/cli.js")], True\n',encoding='utf-8')
                mf.write(root/'runtime/dukascopy/runtime.json',{'entry':'node_modules/dukascopy-node/cli.js'})
                node_path=root/'runtime/node'/('node.exe' if os.name=='nt' else 'node')
                node_path.parent.mkdir(parents=True)
                node_path.touch()
                for name in ('mt5sim-cpp','mt5sim-gui','mt5-inference-cli'):
                    native=root/'bin'/(name+('.exe' if os.name=='nt' else ''));native.touch();native.chmod(0o755)
                os.environ['PATH']=os.pathsep.join([str(development/'bin'),'.',str(root/'runtime/node'),os.environ['PATH']])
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
                self.assertTrue(data['clean_environment'])
                self.assertTrue(data['private_runtime_not_on_path'])
                self.assertEqual(Path(data['commands']['mt5-download-dukascopy-ticks']).resolve(),command.resolve())
                parts=[Path(part) for part in data['path_entries']]
                self.assertTrue(all(part.is_absolute() for part in parts))
                self.assertFalse(any(part.resolve().is_relative_to(development.resolve()) or
                                     part.resolve().is_relative_to((root/'runtime').resolve()) for part in parts))
                actual_node=Path(data['dukascopy']['node'])
                self.assertTrue(actual_node.is_absolute())
                self.assertEqual(actual_node.resolve(strict=True),node_path.resolve(strict=True))
                self.assertEqual(os.environ['MT5_ROOT'],str(development))
                # Run the real developer probe without requiring MSVC on a
                # test workstation. The compiler branch is tested separately.
                # Importing its shipped helper must not add bytecode to the
                # managed program directory, even when it is writable.
                shutil.copy2(ROOT/'packaging/python/developer_probe.py',root/'python/developer_probe.py')
                inventory=root/'installed-payload.json'
                mf.write(inventory,mf.payload_inventory(root))
                before=mf.verify_installed_payload(root)
                probe_env=bootstrap.terminal_environment(root.resolve(),config,target,user)
                developer=subprocess.run([scripts/('python.exe' if os.name=='nt' else 'python'),
                    '-X','utf8','-I',root/'python/terminal_probe.py','--developer'],
                    cwd=user,env=probe_env,text=True,encoding='utf-8',capture_output=True,timeout=120)
                self.assertEqual(developer.returncode,0,developer.stderr)
                measured=json.loads(developer.stdout)
                self.assertTrue(measured['developer'])
                self.assertFalse(measured['msvc_ready'])
                self.assertFalse(measured['compiler_probe'])
                self.assertEqual(mf.verify_installed_payload(root),before)
                self.assertFalse((root/'python/__pycache__').exists())
                with patch.object(bootstrap.subprocess,'call',return_value=0) as call:
                    bootstrap.terminal(root,config)
                    self.assertEqual(call.call_args.kwargs['cwd'],user)
                    self.assertEqual(call.call_args.kwargs['env']['VIRTUAL_ENV'],str(target))
                    self.assertNotIn('PYTHONPATH',call.call_args.kwargs['env'])
                    for key in ('MT5_PROJECTS','MT5SIM_FILES_ROOT','CONDA_PREFIX','NODE_OPTIONS','NPM_CONFIG_REGISTRY',
                                'QT_PLUGIN_PATH','CMAKE_PREFIX_PATH','MARKETFORGE_SDK_ROOT'):
                        self.assertNotIn(key,call.call_args.kwargs['env'])
                    parts=[Path(part) for part in call.call_args.kwargs['env']['PATH'].split(os.pathsep)]
                    self.assertFalse(any(part.resolve().is_relative_to(development.resolve()) or
                                         part.resolve().is_relative_to((root/'runtime').resolve()) for part in parts))
                    self.assertEqual(call.call_args.kwargs['env']['MARKETFORGE_INSTALL_ROOT'],str(root.resolve()))
                    self.assertIn('/k' if os.name=='nt' else '--norc',call.call_args.args[0])
                # The public wrapper still exists, but is not a substitute for
                # the selected venv entry point when running in the terminal.
                command.unlink()
                bad=subprocess.run(args,text=True,encoding='utf-8',errors='replace',capture_output=True,timeout=120)
                self.assertNotEqual(bad.returncode,0)
                self.assertIn('Terminal command resolved outside selected installation',bad.stderr)


    @unittest.skipUnless(os.name=='nt','Windows junction aliases required')
    def test_windows_terminal_path_isolation_rejects_aliases(self):
        # Exercise equivalent directory spellings independently of whether
        # NTFS short-name generation is enabled on the test machine.
        with tempfile.TemporaryDirectory() as d:
            base=Path(d).resolve()
            root=base/'Installed package';config=self.config(root)
            user=base/'User data';target=user/'.venv/test'
            foreign=base/'Foreign development';ordinary=base/'Ordinary tools'
            for path in (root/'bin',root/'runtime/node',foreign/'bin',ordinary,target/'Scripts'):
                path.mkdir(parents=True)
            installed_alias=base/'Installed alias';foreign_alias=base/'Foreign alias'
            aliases=[]
            try:
                for alias,destination in ((installed_alias,root),(foreign_alias,foreign)):
                    subprocess.run([os.environ['ComSpec'],'/d','/c','mklink','/J',str(alias),str(destination)],
                                   check=True,capture_output=True,timeout=30)
                    aliases.append(alias)
                inherited=os.pathsep.join(map(str,(installed_alias/'runtime/node',
                                                   installed_alias/'bin',foreign_alias/'bin',ordinary)))
                with patch.dict(os.environ,{'MARKETFORGE_HOME':str(user),'MT5_ROOT':str(foreign),
                                            'PATH':inherited}):
                    env=bootstrap.terminal_environment(root,config,target,user)
                    paths=[Path(part).resolve() for part in env['PATH'].split(os.pathsep)]
                    self.assertEqual(paths,[target/'Scripts',root/'bin',ordinary])
                    gui=bootstrap.cli_environment(root,config,target,user,'mt5-data-manager')
                    self.assertEqual([Path(part).resolve() for part in gui['PATH'].split(os.pathsep)],
                                     [target/'Scripts',ordinary])
                self.assertEqual(installed_alias.resolve(),root)
                self.assertEqual(foreign_alias.resolve(),foreign)
            finally:
                for alias in reversed(aliases):alias.rmdir()

    @unittest.skipUnless(os.name=='nt','Windows cmd.exe required')
    def test_localized_codepage_capture_strips_punctuation(self):
        with tempfile.TemporaryDirectory() as d:
            script=Path(d)/'codepage.cmd'
            for line,expected in [('Aktive Codepage: 850.','850'),
                                  ('Aktive Codepage: 65001.','65001'),
                                  ('Active code page: 437','437')]:
                with self.subTest(line=line):
                    capture=package.capture_codepage('MF_TEST_CP').replace("('chcp')", "('echo "+line+"')")
                    script.write_text('@echo off\r\nsetlocal DisableDelayedExpansion\r\n'+capture+
                                      'if not "%MF_TEST_CP%"=="'+expected+'" exit /b 42\r\n',newline='')
                    result=subprocess.run(check.cmd_command(os.environ['ComSpec'],script,''),
                                          capture_output=True,timeout=30)
                    self.assertEqual(result.returncode,0,result.stdout+result.stderr)

    @unittest.skipUnless(os.name=='nt','Windows GUI launcher requires Windows')
    def test_windowed_data_manager_launcher_executes_in_selected_venv(self):
        with tempfile.TemporaryDirectory(prefix='MF launcher ') as d:
            root=Path(d)/'installed package ü 日本';config=self.config(root)
            config['entry_points']={'mt5-data-manager':'mt5-gui-fixture'}
            config['python_version']='1.0'
            config['wheels']=[{'name':'mt5-gui-fixture','component':'common_py'}]
            mf.write(root/'python/distribution.json',config)
            (root/'bin').mkdir()
            launcher=package.compile_data_manager_launcher(root)
            with launcher.open('rb') as binary:
                header=binary.read(64)
                self.assertEqual(header[:2],b'MZ')
                binary.seek(struct.unpack_from('<I',header,60)[0])
                pe=binary.read(94)
                self.assertEqual(pe[:4],b'PE\0\0')
                self.assertEqual(struct.unpack_from('<H',pe,92)[0],2)
            user=Path(d)/'User data ü 日本'
            env={**os.environ,'MARKETFORGE_HOME':str(user),'MT5_ROOT':str(Path(d)/'wrong root'),
                 'MT5_PROJECTS':str(Path(d)/'wrong projects'),'NODE_OPTIONS':'--foreign',
                 'QT_PLUGIN_PATH':str(Path(d)/'foreign Qt')}
            logs=user/'Logs/DataManager'
            with patch.dict(os.environ,env):
                # No configured Python: fail promptly and retain the diagnostic.
                result=subprocess.run([str(launcher),'--check'],env=env,timeout=30)
                self.assertNotEqual(result.returncode,0)
                self.assertIn('Python tools are not configured',next(logs.glob('launcher-*.log')).read_text(encoding='utf-8'))
                target=bootstrap.venv_root(config)/'test'
                venv.EnvBuilder(with_pip=False).create(target)
                ptr=bootstrap.pointer(config);ptr.parent.mkdir(parents=True,exist_ok=True)
                ptr.write_text(str(target)+'\n',encoding='utf-8')
                marker=target/'marketforge-environment.json'
                mf.write(marker,{'version':config['version'],'lock_digest':'wrong'})
                result=subprocess.run([str(launcher),'--check'],env=env,timeout=30)
                self.assertNotEqual(result.returncode,0)
                mf.write(marker,{'version':config['version'],'lock_digest':config['lock_digest'],'installation_root':str(Path(d)/'foreign')})
                result=subprocess.run([str(launcher),'--check'],env=env,timeout=30)
                self.assertNotEqual(result.returncode,0)
                mf.write(marker,{'version':config['version'],'lock_digest':config['lock_digest'],'installation_root':str(root.resolve())})
                site_packages=target/'Lib/site-packages'
                metadata=site_packages/'mt5_gui_fixture-1.0.dist-info';metadata.mkdir(parents=True)
                (metadata/'METADATA').write_text('Metadata-Version: 2.1\nName: mt5-gui-fixture\nVersion: 1.0\n',encoding='utf-8')
                (metadata/'entry_points.txt').write_text('[console_scripts]\nmt5-data-manager = gui_fixture:main\n',encoding='utf-8')
                lock=mf.read(root/'suite.lock.json')
                info={'component':'common_py','commit':lock['components']['common_py']['commit'],
                      'suite_commit':lock['suite_commit'],'version':config['version'],
                      'python_version':config['python_version'],'lock_digest':config['lock_digest']}
                mf.write(site_packages/'marketforge_build/common_py.json',info)
                (metadata/'RECORD').write_text('marketforge_build/common_py.json,,\n',encoding='utf-8')
                (site_packages/'gui_fixture.py').write_text(
                    'import os,sys\n'
                    'def main():\n'
                    '    assert sys.argv==["mt5-data-manager"]\n'
                    '    assert "MT5_PROJECTS" not in os.environ\n'
                    '    assert "NODE_OPTIONS" not in os.environ\n'
                    '    print("fixture entry called")\n'
                    '    return 0\n',encoding='utf-8')
                existing=set(logs.glob('launcher-*.log'))
                result=subprocess.run([str(launcher),'--check'],env=env,timeout=120)
                created=set(logs.glob('launcher-*.log'))-existing
                self.assertEqual(len(created),1)
                text=created.pop().read_text(encoding='utf-8')
                self.assertEqual(result.returncode,0,text)
                report=json.loads(next(line.removeprefix('[DATA_MANAGER_LAUNCHER] ') for line in text.splitlines()
                                       if line.startswith('[DATA_MANAGER_LAUNCHER] ')))
                self.assertFalse(report['console'])
                for name,path in [('root',user),('prefix',target),('store',user/'MarketData'),
                                  ('cwd',user),('executable',target/'Scripts/pythonw.exe')]:
                    self.assertEqual(Path(report[name]).resolve(),path.resolve())
                self.assertTrue(report['isolated'])
                alias=target.parent/'redirected'
                subprocess.run([os.environ['ComSpec'],'/d','/c','mklink','/J',str(alias),str(target)],
                               check=True,capture_output=True,timeout=30)
                try:
                    ptr.write_text(str(alias),encoding='utf-8')
                    self.assertEqual(bootstrap.doctor_report(root,config)['status'],'invalid')
                    bad=subprocess.run([str(launcher),'--check'],env=env,timeout=30)
                    self.assertNotEqual(bad.returncode,0)
                finally:
                    ptr.write_text(str(target),encoding='utf-8')
                    alias.rmdir()
                mf.write(site_packages/'marketforge_build/common_py.json',{**info,'commit':'f'*40})
                bad=subprocess.run([str(launcher),'--check'],env=env,timeout=120)
                self.assertNotEqual(bad.returncode,0)
                mf.write(site_packages/'marketforge_build/common_py.json',info)
                # Also exercise the actual entry-point dispatch, not just probe mode.
                log=logs/'dispatch.log'
                result=subprocess.run([str(target/'Scripts/pythonw.exe'),'-X','utf8','-I',str(root/'python/setup.py'),
                                       '--root',str(root),'gui','--log',str(log)],env=env,timeout=120,
                                      creationflags=subprocess.CREATE_NO_WINDOW)
                self.assertEqual(result.returncode,0,log.read_text(encoding='utf-8'))
                self.assertIn('fixture entry called',log.read_text(encoding='utf-8'))

    def test_windows_simulator_probe_uses_native_executable_and_shortcut_directory(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'installed package ü'
            binary=root/'bin/mt5sim-gui.exe';binary.parent.mkdir(parents=True)
            pe=bytearray(158);pe[:2]=b'MZ';struct.pack_into('<I',pe,60,64)
            pe[64:68]=b'PE\0\0';struct.pack_into('<H',pe,88,0x20b)
            struct.pack_into('<H',pe,156,2);binary.write_bytes(pe)
            style=root/'bin/plugins/styles/qmodernwindowsstyle.dll';style.parent.mkdir(parents=True);style.touch()
            verification=object.__new__(check.Verification)
            verification.env={'PATH':'developer','MARKETFORGE_HOME':'override','MT5_ROOT':'development',
                              'PYTHONPATH':'foreign','VIRTUAL_ENV':'foreign','QT_PLUGIN_PATH':'foreign'}
            system=Path(d)/'Windows'
            with patch.dict(os.environ,{'SystemRoot':str(system)}), \
                 patch.object(verification,'command',return_value='platform=windows\nstyle=windows11\nwindow=shown') as command:
                report=verification.windows_simulator_probe(root)
                self.assertEqual(report['window'],'shown')
                self.assertEqual(command.call_args.args[0],[binary,'--gui-probe'])
                self.assertEqual(command.call_args.kwargs['cwd'],binary.parent)
                env=command.call_args.kwargs['env']
                self.assertEqual(env['PATH'],os.pathsep.join(map(str,[binary.parent,system/'System32',system])))
                self.assertEqual(env['QT_QPA_PLATFORM'],'windows')
                self.assertEqual(env['MT5_ROOT'],'development')
                for variable in ('MARKETFORGE_HOME','PYTHONPATH','VIRTUAL_ENV','QT_PLUGIN_PATH'):
                    self.assertNotIn(variable,env)
                self.assertEqual(verification.env['MARKETFORGE_HOME'],'override')
                command.reset_mock()
                struct.pack_into('<H',pe,156,3);binary.write_bytes(pe)
                with self.assertRaisesRegex(ValueError,'GUI subsystem'):
                    verification.windows_simulator_probe(root)
                command.assert_not_called()

    def test_windows_shortcut_is_native_and_terminal_separate(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);config=self.config(root)
            package.launchers(root,config,'windows')
            terminal=(root/'bin/marketforge-terminal.cmd').read_text()
            self.assertIn('-Mode Terminal -Root "%~dp0.." %*',terminal)
            setup=(root/'bin/marketforge-python-setup.cmd').read_text()
            self.assertIn('-Mode Doctor -Root "%~dp0.." %*',(root/'bin/marketforge-python-doctor.cmd').read_text())
            self.assertIn('-Mode Setup -Root "%~dp0.." %*',setup)
            script=(ROOT/'packaging/windows/python.ps1').read_text()
            parameters,body=script.split("$ErrorActionPreference='Stop'",1)
            self.assertNotIn('$PSScriptRoot',parameters)
            self.assertIn('Split-Path -Parent $PSScriptRoot',body)
            self.assertNotIn('-Mode Setup',terminal)
            installer=(ROOT/'packaging/windows/installer.nsi').read_text()
            simulator_links=[line.strip() for line in installer.splitlines()
                             if line.strip().startswith('CreateShortCut ') and 'Simulator.lnk"' in line]
            self.assertEqual(simulator_links,[
                r'CreateShortCut "$SMPROGRAMS\MarketForge ${MF_VERSION}\Simulator.lnk" "$INSTDIR\bin\mt5sim-gui.exe"',
                r'CreateShortCut "$DESKTOP\MarketForge ${MF_VERSION} Simulator.lnk" "$INSTDIR\bin\mt5sim-gui.exe"'])
            self.assertNotIn('marketforge-simulator.cmd', '\n'.join(simulator_links))
            self.assertIn(r'Delete "$INSTDIR\bin\marketforge-simulator.cmd"',installer)
            self.assertFalse((root/'bin/marketforge-simulator.cmd').exists())
            self.assertIn('MarketForge Terminal.lnk" "$INSTDIR\\bin\\marketforge-terminal.cmd"',installer)
            self.assertIn('/NOPYTHON',installer)
            self.assertIn('UnselectSection ${PythonTools}',installer)

if __name__=='__main__':unittest.main()
