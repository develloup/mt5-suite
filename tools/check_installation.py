#!/usr/bin/env python3
"""Verify actual delivered installers on fresh GitHub-hosted machines.

Without --execute this only prints a plan. No component is built here.
"""
import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import stat
import sys
import tempfile
import time
import traceback

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import marketforge as mf
from replay_fixture_transport import restore as restore_replay_fixture
from check_data_manager import replay as data_manager_replay, validate_handoff
import qt_runtime as qt
from windows_shortcut import verify_shortcut

REQUIRED=('fresh_install','native','python','reinstall','uninstall','data_preserved')


def installed_version(text,expected):
    if text.strip()!=expected:raise ValueError(f'Installed version mismatch: {text!r}, expected {expected}')


def nsis_command(executable,arguments,directory,uninstall=False):
    # NSIS parses the unquoted remainder after /D= or _?=, even with spaces.
    # subprocess's list quoting would put quotes around this special last token.
    command=subprocess.list2cmdline([str(executable)])
    for argument in map(str,arguments):
        if argument.startswith(('/PYTHON=','/DATAROOT=')):
            key,value=argument.split('=',1)
            command+=' '+key+'='+subprocess.list2cmdline([value])
        else:command+=' '+subprocess.list2cmdline([argument])
    return command+(' _?=' if uninstall else ' /D=')+str(directory)


def cmd_command(executable,launcher,option):
    # cmd /s /c needs an outer pair around a quoted executable with spaces.
    return f'{subprocess.list2cmdline([str(executable)])} /d /s /c ""{launcher}" {option}"'


def installer_file(folder,version,windows):
    name=mf.installer_name(version,'windows' if windows else 'linux')
    paths=list(folder.rglob(name))
    if len(paths)!=1:raise ValueError('Missing/ambiguous installer: '+name)
    return paths[0].resolve()


def windows_programs(desktop=False):
    # FOLDERID_Programs, current user, same shell context as NSIS $SMPROGRAMS.
    import ctypes
    import uuid
    from ctypes import wintypes
    folder=(ctypes.c_ubyte*16).from_buffer_copy(
        uuid.UUID('B4BFCC3A-DB2C-424C-B029-7FE99A87C641' if desktop else
                  'A77F5D77-2E2B-44C3-A6A2-ABA601054A51').bytes_le)
    result=ctypes.c_void_p()
    get=ctypes.windll.shell32.SHGetKnownFolderPath
    get.argtypes=[ctypes.c_void_p,wintypes.DWORD,wintypes.HANDLE,ctypes.POINTER(ctypes.c_void_p)]
    get.restype=ctypes.c_long
    free=ctypes.windll.ole32.CoTaskMemFree
    free.argtypes=[ctypes.c_void_p];free.restype=None
    try:
        hr=get(ctypes.byref(folder),0,None,ctypes.byref(result))
        if hr or not result.value:
            raise OSError(f'SHGetKnownFolderPath(Programs) failed: 0x{hr & 0xffffffff:08x}')
        return Path(ctypes.wstring_at(result.value))
    finally:
        if result.value:free(result)


def remove_test_tree(path,windows):
    def retry(function,name,error):
        if not windows or not isinstance(error,PermissionError):raise error
        info=os.lstat(name)
        # Never change attributes through a junction or symbolic link.
        if getattr(info,'st_file_attributes',0) & stat.FILE_ATTRIBUTE_REPARSE_POINT:raise error
        os.chmod(name,stat.S_IREAD|stat.S_IWRITE)
        function(name)
    shutil.rmtree(path,onexc=retry)


def environment(output,windows):
    result={k:v for k,v in os.environ.items() if not k.startswith(('PYTHON','PIP_','QT_')) and k not in
            {'VIRTUAL_ENV','CONDA_PREFIX','LD_LIBRARY_PATH','LD_PRELOAD','QTDIR'}}
    result['PYTHONUTF8']='1';result['QT_QPA_PLATFORM']='offscreen'
    # Disposable test data, with a space and non-ASCII path for the venv launchers.
    result['LOCALAPPDATA' if windows else 'XDG_DATA_HOME']=str(output/'User data ü')
    # Exercise the documented defaults, not a mandatory override.
    result.pop('MARKETFORGE_HOME',None)
    result.pop('MARKETFORGE_INFERENCE_BACKEND',None)
    result['HOME']=str(output/'User data ü')
    # Preserve the real Windows shell profile; only application data is isolated.
    result['XDG_CONFIG_HOME']=str(output/'User data ü'/'xdg-config')
    result['XDG_CACHE_HOME']=str(output/'User data ü'/'xdg-cache')
    return result


def verify_windows_distribution(root,user,lock,examples=None):
    example_names=tuple(mf.workspace.name(lock,key) for key in ("experts","indicators","inferences"))
    if examples is None:examples=example_names
    sdk=root/'sdk'
    identity=mf.read(sdk/'marketforge-sdk.json')
    if (identity.get('version')!=lock['version'] or identity.get('lock_digest')!=mf.digest(lock)
            or identity.get('platform')!='windows' or identity.get('configuration')!='Release'
            or set(identity.get('families',[]))!=set(mf.INFERENCE_FAMILIES)):
        raise ValueError('Wrong installed SDK identity')
    inventory=mf.read(sdk/'SHA256SUMS.json')
    if inventory!={p.relative_to(sdk).as_posix():mf.file_sha256(p) for p in sdk.rglob('*')
                   if p.is_file() and p!=sdk/'SHA256SUMS.json'}:
        raise ValueError('Installed SDK inventory mismatch')
    for name in ('cmake/MarketForgeSDK.cmake','include/mt5sim/program_api.h',
                 'lib/mt5sim_sdk_network.lib',*(f'inference/{family}/lib/mt5_inference.lib' for family in mf.INFERENCE_FAMILIES)):
        if not (sdk/name).is_file():raise ValueError('Missing installed SDK export: '+name)
    for folder in (*mf.workspace.directories(lock),
                   *(str(mf.workspace.path(lock,Path(),key)/child) for key,child in
                     (('logs','Installer'),('logs','Simulator'),('reports','Backtests'),('output','Backtests')))):
        if not (user/folder).is_dir():raise ValueError('Missing installed data directory: '+folder)
    for folder in example_names:
        base=user/folder
        if folder not in examples:
            if any(base.iterdir()):raise ValueError('Unselected example payload: '+folder)
            continue
        if not (base/'CMakeLists.txt').is_file() or not any(base.rglob('*.cpp')):
            raise ValueError('Missing installed source project: '+folder)
        if any(p.is_dir() and p.name.lower()=='examples' for p in base.rglob('*')):
            raise ValueError('Unexpected Examples directory: '+folder)
        if folder!=mf.workspace.name(lock,'inferences') and not any(base.glob('*.dll')):
            raise ValueError('Missing installed module: '+folder)
    for family in (mf.INFERENCE_FAMILIES if mf.workspace.name(lock,"inferences") in examples else ()):
        base=mf.workspace.path(lock,user,'inferences')/family
        if not (base/'CMakePresets.json').is_file() or not (base/'example_inference.dll').is_file() or not any(base.rglob('*.cpp')):
            raise ValueError('Missing installed inference example: '+family)
    for folder in ('eas','indicators'):
        if (root/'bin'/folder).exists():raise ValueError('Example modules retained in program directory: '+folder)


class Verification:
    def __init__(self,lock,installers,output):
        self.lock=lock;self.installers=installers;self.output=output;self.windows=sys.platform=='win32'
        self.dukascopy_test=ROOT/'.marketforge/dukascopy-qualification.py'
        self.data_manager_test=ROOT/'.marketforge/data-manager-qualification.py'
        self.env=environment(output,self.windows);self.checked={};self.pending={};self.venvs=[];self.user_files={};self.public_files={}
        self.user=output/'User data ü';self.user.mkdir(parents=True)
        self.managed_user=self.user/('MarketForge' if self.windows else '.marketforge')
        self.legacy_user=self.user/('MarketForge' if self.windows else 'marketforge')
        self.sentinel=self.user/'models-and-results.txt';self.sentinel.write_text('preserve user data\n')
        self.install_attempt=0
        self.development_files={}
        if mf.managed_layout(lock):
            # Leave a simulated development tree in the environment. The
            # application must not adopt or modify it, even on first startup.
            development=self.user/'Exchange/Metatrader5'
            for folder in (*[mf.workspace.path(lock,development,key) for key in ('market_store','experts','indicators','libraries','models','runtime','files')],
                           self.user/'.mtsim',self.user/'Projects/Production'):
                folder.mkdir(parents=True,exist_ok=True)
                sentinel=folder/'keep.txt';sentinel.write_bytes(b'development data\n')
                self.development_files[sentinel]=sentinel.read_bytes()
            self.development_tree={p for base in (self.user/'Exchange',self.user/'.mtsim',self.user/'Projects')
                                   for p in base.rglob('*')}
            self.env.update(mf.workspace.environment(lock,development),MT5_PROJECTS=str(self.user/'Projects/Production'),
                            MT5SIM_RUNTIME_DATA_ROOT=str(mf.workspace.path(lock,development,'runtime')),
                            MT5SIM_FILES_ROOT=str(mf.workspace.path(lock,development,'files')))

        mf.write(output/'verification.lock.json',lock)
        self.evidence={'version':lock['version'],'lock_digest':mf.digest(lock),'checks':self.checked,
                       'upgrade_from':lock.get('verification',{}).get('upgrade_from'),'profile':'base',
                       'python':sys.version,'platform':sys.platform}

    def command(self,args,timeout=600,env=None,expect_error=None,cwd=None):
        with (self.output/'commands.log').open('a',encoding='utf-8') as stream:
            stream.write('\n$ '+(args if isinstance(args,str) else repr(list(map(str,args))))+'\n');stream.flush()
            result=subprocess.run(args if isinstance(args,str) else list(map(str,args)),cwd=self.output if cwd is None else cwd,
                env=env or self.env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                text=True,encoding='utf-8',errors='replace',timeout=timeout)
            stream.write(result.stdout);stream.write(f'\nExit: {result.returncode}\n')
        if expect_error is not None:
            if not result.returncode or expect_error not in result.stdout:
                raise RuntimeError(f'Expected failure {expect_error!r}; got {result.returncode}: {result.stdout[-4000:]}')
            return result.stdout
        if result.returncode:raise RuntimeError(f'Command failed ({result.returncode}, 0x{result.returncode & 0xffffffff:08X}): {args!r}; see {self.output / "commands.log"}\n{result.stdout[-4000:]}')
        return result.stdout

    def root(self,version):
        if self.windows:return self.output/'Program Files'/'MarketForge'/version
        if version == self.lock['version']:
            return mf.linux_payload_root(self.lock)
        # v1.0 used /opt; managed releases start with v1.1.
        if mf.managed_layout(self.lock) and tuple(map(int,mf.versions(version)['numeric'].split('.'))) >= (1,1,0):
            return mf.linux_payload_root(self.lock)
        return Path('/opt/marketforge')

    def nsis_log_tail(self,diagnostic):
        try:return diagnostic.read_text(encoding='utf-16-le',errors='replace')[-8000:]
        except FileNotFoundError:return 'No NSIS diagnostic written'
        except OSError as error:return f'Unable to read NSIS diagnostic: {error}'

    def upgrade_snapshot(self,pid,diagnostic,elapsed):
        mf.console_print(f'[REMOVEOLD] elapsed={elapsed:.0f}s installer PID={pid}')
        mf.console_print('NSIS diagnostic:\n'+self.nsis_log_tail(diagnostic))
        for version in (self.evidence['upgrade_from'],self.lock['version']):
            root=self.root(version)
            mf.console_print(f'[REMOVEOLD] version={version} executable={(root/"bin/mt5sim-cpp.exe").exists()} uninstaller={(root/"Uninstall.exe").exists()}')
            import winreg
            key=f'Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\MarketForge-{version}'
            try:
                with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key,0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as handle:
                    location,_=winreg.QueryValueEx(handle,'InstallLocation')
                mf.console_print(f'[REMOVEOLD] registered {version}: {location}')
            except FileNotFoundError:mf.console_print(f'[REMOVEOLD] no registration for {version}')
            except OSError as error:mf.console_print(f'[REMOVEOLD] registry lookup failed: {error}')
        # Snapshot only this installer's process tree, before terminating it.
        ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        script=(
            '[Console]::OutputEncoding=[Text.Encoding]::UTF8; '
            f'$root={int(pid)}; $all=@(Get-CimInstance Win32_Process -ErrorAction Stop); '
            '$ids=@($root); do { $count=$ids.Count; '
            '$ids=@($ids + @($all | Where-Object { $_.ParentProcessId -in $ids } | '
            'ForEach-Object { $_.ProcessId }) | Select-Object -Unique) } while ($ids.Count -gt $count); '
            '$all | Where-Object { $_.ProcessId -in $ids } | ForEach-Object { '
            '$p=Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue; '
            '[pscustomobject]@{PID=$_.ProcessId; Parent=$_.ParentProcessId; Name=$_.Name; '
            'CommandLine=$_.CommandLine; CPU=$p.CPU; Window=$p.MainWindowTitle; Responding=$p.Responding} } '
            '| ConvertTo-Json -Depth 3'
        )
        result=subprocess.run([ps,'-NoProfile','-NonInteractive','-Command',script],
                              capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=15)
        mf.console_print('Installer process tree:\n'+(result.stdout.strip() or '(no running descendants)'))
        if result.stderr:mf.console_print(result.stderr.strip())

    def monitored_removeold(self,command,env,diagnostic,timeout=420):
        # A regular file avoids waiting forever on pipes inherited by a child
        # of an installer that has already exited. Inspect the active tree.
        log=self.output/'removeold-output.log'
        mf.console_print('[REMOVEOLD] starting '+command)
        try:
            with log.open('wb') as stream:
                process=subprocess.Popen(command,cwd=self.output,env=env,stdout=stream,stderr=subprocess.STDOUT)
                started=time.monotonic()
                try:
                    while True:
                        remaining=timeout-(time.monotonic()-started)
                        if remaining <= 0:
                            raise subprocess.TimeoutExpired(command,timeout)
                        try:
                            code=process.wait(timeout=min(30,remaining))
                            break
                        except subprocess.TimeoutExpired:
                            try:self.upgrade_snapshot(process.pid,diagnostic,time.monotonic()-started)
                            except Exception as error:mf.console_print(f'Upgrade snapshot failed: {error}')
                except BaseException:
                    if process.poll() is None:
                        # Only this installer PID and its descendants on this disposable runner.
                        try:
                            result=subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],
                                                  capture_output=True,text=True,errors='replace',timeout=20)
                            mf.console_print(result.stdout+result.stderr)
                        except Exception as error:mf.console_print(f'Process-tree termination failed: {error}')
                        try:
                            if process.poll() is None:process.kill()
                            process.wait(timeout=15)
                        except Exception as error:mf.console_print(f'Installer termination failed: {error}')
                    raise
        finally:
            try:
                if log.exists():mf.console_print('REMOVEOLD stdout/stderr:\n'+log.read_bytes()[-8000:].decode('utf-8',errors='replace'))
                mf.console_print('NSIS diagnostic:\n'+self.nsis_log_tail(diagnostic))
            except Exception as error:mf.console_print(f'Unable to read installer logs: {error}')
        if code:raise RuntimeError(f'REMOVEOLD installer failed ({code}, 0x{code & 0xffffffff:08X})')
        mf.console_print('[REMOVEOLD] installer exited successfully; checking registration and preserved data')

    def install(self,file,version,native_only=False,extra=()):
        root=self.root(version);reinstall=version in self.pending;self.pending[version]=root
        if self.windows:
            options=['/S','/NOPYTHON'] if native_only else ['/S','/PYTHON='+sys.executable]
            self.install_attempt+=1
            diagnostic=self.output/f'nsis-install-{self.install_attempt:03d}.log'
            command=nsis_command(file,[*options,*extra],root)
            env={**self.env,'MARKETFORGE_INSTALL_DIAGNOSTIC':str(diagnostic)}
            mf.console_print(f'Install {version}: {", ".join(options+list(extra))}')
            try:
                if '/REMOVEOLD' in extra and self.evidence.get('diagnostic_mode')=='upgrade':
                    self.monitored_removeold(command,env,diagnostic)
                else:self.command(command,timeout=1200,env=env)
            except (RuntimeError,subprocess.TimeoutExpired) as error:
                raise RuntimeError(f'{error}\nNSIS diagnostic:\n{self.nsis_log_tail(diagnostic)}') from error
        else:
            self.command(['sudo','-n','apt-get','install','-y',*(['--reinstall'] if reinstall else []),*(['--no-install-recommends'] if native_only else []),file],timeout=600)
            if version == self.lock['version'] and mf.managed_layout(self.lock):
                user=self.managed_user
                paths=self.command(['/usr/bin/mt5sim-cpp','--marketforge-paths'])
                mf.verify_managed_paths(root,user,paths,lock=self.lock)
            # The DEB has no root postinst; set up Python as the normal user.
            if not native_only:
                self.command([sys.executable,'-X','utf8','-I',root/'python/setup.py','--root',root,'setup','--profile','base'],timeout=1200)
        installed=mf.read(root/'suite.lock.json')
        if installed['version']!=version or (version==self.lock['version'] and mf.digest(installed)!=mf.digest(self.lock)):
            raise ValueError('Wrong installed manifest/baseline')
        self.registration(root,version,True)
        return root

    def registration(self,root,version,present):
        if not self.windows:
            if present:
                for name in ('mt5sim-cpp','mt5sim-gui','mt5-inference-cli','marketforge-python-setup'):
                    if not os.access('/usr/bin/'+name,os.X_OK):raise ValueError('Missing DEB launcher: '+name)
                if not Path('/usr/share/applications/marketforge.desktop').is_file():raise ValueError('Missing desktop entry')
                if version==self.lock['version'] and mf.managed_layout(self.lock):
                    if not Path('/usr/share/applications/marketforge-terminal.desktop').is_file():raise ValueError('Missing terminal desktop entry')
                    for desktop,command,terminal in [('marketforge','mt5sim-gui','false'),('marketforge-terminal','marketforge-terminal','true')]:
                        fields=dict(line.split('=',1) for line in Path('/usr/share/applications',desktop+'.desktop').read_text(encoding='utf-8').splitlines() if '=' in line)
                        if fields.get('Exec')!=command or fields.get('Terminal')!=terminal:
                            raise ValueError('Wrong desktop launcher: '+desktop)
                    config=mf.read(root/'python/distribution.json')
                    data_manager='mt5-data-manager' in config['entry_points']
                    manager_desktop=Path('/usr/share/applications/marketforge-data-manager.desktop')
                    if manager_desktop.is_file()!=data_manager:
                        raise ValueError('Incorrect Data Manager desktop registration')
                    manager_icon=Path('/usr/share/icons/hicolor/scalable/apps/marketforge-data-manager.svg')
                    packaged_icon=root/'share/icons/marketforge-data-manager.svg'
                    if manager_icon.is_file()!=data_manager or packaged_icon.is_file()!=data_manager:
                        raise ValueError('Incorrect Data Manager desktop icon registration')
                    if data_manager:
                        fields=dict(line.split('=',1) for line in manager_desktop.read_text(encoding='utf-8').splitlines() if '=' in line)
                        if (fields.get('Exec')!='mt5-data-manager' or fields.get('Terminal')!='false'
                                or fields.get('Icon')!='marketforge-data-manager'):
                            raise ValueError('Wrong Data Manager desktop launcher')
                        if mf.file_sha256(manager_icon)!=mf.file_sha256(packaged_icon):
                            raise ValueError('Wrong Data Manager desktop icon')
                    commands=('mt5sim-cpp','mt5sim-gui','mt5-inference-cli','marketforge-python-setup',
                              'marketforge-python-doctor','marketforge-terminal',*config['entry_points'])
                    public=[Path('/usr/share/applications/marketforge.desktop'),
                            Path('/usr/share/applications/marketforge-terminal.desktop'),
                            Path('/usr/share/icons/hicolor/scalable/apps/marketforge.svg')]
                    if data_manager:public.extend((manager_desktop,manager_icon))
                    for name in commands:
                        link=Path('/usr/bin',name)
                        if not link.is_symlink() or link.resolve()!=(root/'bin'/name).resolve() or not os.access(link,os.X_OK):
                            raise ValueError('Wrong public executable target: '+name)
                        public.append(link)
                    if not all(path.exists() for path in public):raise ValueError('Missing DEB public file')
                    self.public_files[version]=public
            return
        import winreg
        key='Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\MarketForge-'+version
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key,0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as handle:
                if not present:raise ValueError('Uninstall registration was retained')
                if winreg.QueryValueEx(handle,'DisplayVersion')[0]!=version:raise ValueError('Wrong installer registration version')
                if Path(winreg.QueryValueEx(handle,'InstallLocation')[0]).resolve()!=root.resolve():raise ValueError('Wrong install location')
        except FileNotFoundError:
            if present:raise ValueError('Missing uninstall registration')
        # Windows known-folder location; APPDATA can be redirected independently.
        menu=windows_programs()/('MarketForge '+version)
        managed=mf.managed_layout(self.lock) and tuple(map(int,mf.versions(version)['numeric'].split('.'))) >= (1,1,0)
        for name in ('Simulator','MarketForge Terminal' if managed else 'MarketForge Shell','Python einrichten','Deinstallieren'):
            shortcut=menu/(name+'.lnk')
            if shortcut.is_file()!=present:
                raise ValueError(f'Incorrect Start Menu state: {shortcut}; expected present={present}; '
                                 f'entries={sorted(p.name for p in menu.iterdir()) if menu.is_dir() else []}')
        manager=menu/'Data Manager.lnk'
        manager_present=present and 'mt5-data-manager' in mf.read(root/'python/distribution.json')['entry_points']
        if manager.is_file()!=manager_present:
            raise ValueError('Incorrect Data Manager Start Menu state')
        if version==self.lock['version'] and managed:
            for name in ('MarketForge Developer Terminal','SDK','SDK Dokumentation','Installation','Daten'):
                if (menu/(name+'.lnk')).is_file()!=present:
                    raise ValueError('Incorrect additional Start Menu state: '+name)
            for name in ('Simulator','Terminal','Developer Terminal','Data Manager'):
                expected=manager_present if name=='Data Manager' else present
                if (windows_programs(True)/('MarketForge '+version+' '+name+'.lnk')).is_file()!=expected:
                    raise ValueError('Incorrect Desktop state: '+name)
        if present and managed:
            # Simulator shortcuts directly target the native GUI, not a shell.
            targets=[('Simulator',root/'bin/mt5sim-gui.exe'),
                     ('MarketForge Terminal',root/'bin/marketforge-terminal.cmd')]
            if version==self.lock['version']:
                targets.append(('MarketForge Developer Terminal',root/'bin/marketforge-developer-terminal.cmd'))
            if manager_present:targets.append(('Data Manager',root/'bin'/('marketforge-data-manager-gui.exe'
                                       if version==self.lock['version'] else 'mt5-data-manager.cmd')))
            shortcuts=[(menu/(name+'.lnk'),name,target) for name,target in targets]
            if version==self.lock['version']:
                desktop_names={'MarketForge Terminal':'Terminal','MarketForge Developer Terminal':'Developer Terminal'}
                shortcuts.extend((windows_programs(True)/('MarketForge '+version+' '+desktop_names.get(name,name)+'.lnk'),name,target) for name,target in targets)
            for shortcut,name,target in shortcuts:
                current=version==self.lock['version']
                verify_shortcut(shortcut,target,
                                working_directory=target.parent if current and name=='Simulator' else None,
                                icon=root/'share/icons/marketforge-data-manager.ico' if current and name=='Data Manager' else None)

    def windows_distribution(self,root,user,examples=None):
        """Inspect the actual installed SDK and optional source payload."""
        import winreg
        key='Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\MarketForge-'+self.lock['version']
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,key,0,winreg.KEY_READ|winreg.KEY_WOW64_64KEY) as handle:
            if Path(winreg.QueryValueEx(handle,'DataRoot')[0]).resolve()!=user.resolve():
                raise ValueError('Wrong registered data root')
        verify_windows_distribution(root,user,self.lock,examples)
        self.checked['installed_sdk']=True
        self.checked['example_sources']=True
        self.checked['windows_shortcuts']=True

    def windows_simulator_probe(self,root):
        # Match the checked Desktop/Start Menu launch target and working
        # directory. Do not mask a console-subsystem regression with
        # CREATE_NO_WINDOW, and do not inject MARKETFORGE_HOME or Python.
        qt.verify_windows_gui(root)
        binary=root/'bin'
        system=Path(os.environ['SystemRoot'])
        clean={k:v for k,v in self.env.items() if not k.startswith(('PYTHON','PIP_','QT_'))
               and k not in ('MARKETFORGE_HOME','VIRTUAL_ENV','CONDA_PREFIX','QTDIR')}
        clean['PATH']=os.pathsep.join(map(str,[binary,system/'System32',system]))
        clean['QT_QPA_PLATFORM']='windows'
        report=self.command([binary/'mt5sim-gui.exe','--gui-probe'],env=clean,cwd=binary,timeout=60)
        return qt.verify_gui_probe(report,True,desktop=True)

    def native_only(self,root):
        # No Python setup and no inherited SDK/Python path. Verify a real
        # MainWindow, not just the executable's version/help output.
        config=mf.read(root/'python/distribution.json')
        user=self.managed_user
        pointer=mf.workspace.environment_pointer(config,user)
        if pointer.exists() or mf.workspace.venv_base(config,user).exists():raise ValueError('Native-only install created a Python environment')
        clean={k:v for k,v in self.env.items() if not k.startswith(('PYTHON','PIP_'))}
        binary=root/'bin'
        if self.windows:
            system=Path(os.environ['SystemRoot'])
            clean['PATH']=os.pathsep.join(map(str,[binary,system/'System32',system]))
        else:
            clean['PATH']='/usr/bin:/bin'
        clean['QT_QPA_PLATFORM']='windows' if self.windows else 'offscreen'
        if self.windows:
            self.evidence['gui_startup']=self.windows_simulator_probe(root)
            self.evidence['desktop_gui']=self.evidence['gui_startup']
        else:
            report=self.command([binary/'mt5sim-gui','--gui-probe'],env=clean,timeout=60)
            self.evidence['gui_startup']=qt.verify_gui_probe(report,False)
            # Offscreen is useful for CI generally, but not a desktop test.
            # Xvfb exercises the actual shipped xcb platform plugin.
            clean['QT_QPA_PLATFORM']='xcb'
            desktop=self.command(['xvfb-run','-a',binary/'mt5sim-gui','--gui-probe'],env=clean,timeout=60)
            self.evidence['desktop_gui']=qt.verify_gui_probe(desktop,False,desktop=True)
        self.checked['desktop_gui']=True
        paths=self.command([binary/'mt5sim-cpp.exe' if self.windows else '/usr/bin/mt5sim-cpp','--marketforge-paths'],env=clean)
        mf.verify_managed_paths(root,user,paths,lock=self.lock)
        override=self.user/'Override ü'
        path_info=self.command([binary/('mt5sim-cpp.exe' if self.windows else 'mt5sim-cpp'),'--marketforge-paths'],
                               env={**clean,'MARKETFORGE_HOME':str(override)})
        mf.verify_managed_paths(root,override,path_info,lock=self.lock)
        self.checked['default_user_root']=True
        if pointer.exists() or mf.workspace.venv_base(config,user).exists():raise ValueError('GUI startup created a Python environment')
        self.checked['native_only_gui']=True

    def native_ea_check(self,root,module,family,inference,selected):
        executable=root/'bin'/('mt5sim-cpp.exe' if self.windows else 'mt5sim-cpp')
        mf.console_print(f'Native EA check: backend={family}, module={module}')
        try:
            self.command([executable,'ea','check',module],env=selected)
        except Exception as error:
            if self.windows:
                # Diagnostic variants must not turn a failed production invocation
                # into a successful qualification or obscure the original error.
                try:self.diagnose_ea_failure(executable,module,family,inference,selected)
                except Exception as diagnostic:mf.console_print(f'EA diagnostics failed: {diagnostic}')
            raise RuntimeError(f'Installed EA check failed for backend={family}: {error}') from error

    def diagnose_ea_failure(self,executable,module,family,inference,selected):
        mf.console_print(f'EA failure diagnostics: backend={family}, module_sha256={mf.file_sha256(module)}')
        mf.console_print(f'Selected inference DLL: {inference}')
        # Read Windows crash reports before launching further probes. This is
        # best-effort: WER can be disabled or report asynchronously.
        ps=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        script=("[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
                "$events=Get-WinEvent -FilterHashtable @{LogName='Application';ID=1000,1001;"
                "StartTime=(Get-Date).AddMinutes(-10)} -ErrorAction SilentlyContinue; "
                "$events | Where-Object {$_.Message -match 'mt5sim-cpp\\.exe'} | "
                "Select-Object -First 4 TimeCreated,Id,Message | Format-List | Out-String -Width 200")
        try:
            events=self.command([ps,'-NoProfile','-NonInteractive','-Command',script],timeout=30)
            mf.console_print('Windows Application events:\n'+(events.strip() or '(no matching event)'))
        except Exception as error:mf.console_print(f'Windows Application events unavailable: {error}')
        base=self.output/'ea-diagnostics'
        copies=[]
        for name in ('User data u','User data ü'):
            copy=mf.workspace.path(self.lock,base/name/'MarketForge','experts')/module.name
            copy.parent.mkdir(parents=True,exist_ok=True)
            shutil.copy2(module,copy)
            if mf.file_sha256(copy)!=mf.file_sha256(module):raise ValueError('Diagnostic DLL copy differs')
            copies.append(copy)
        cases=[
            ('ascii EA path',copies[0],[],selected),
            ('unicode EA path',copies[1],[],selected),
            ('explicit managed root',module,[],{**selected,'MARKETFORGE_HOME':str(self.managed_user)}),
            ('explicit backend directory',module,['--library-path',inference.parent],selected),
            ('backend directory on PATH',module,[],mf.inference_environment(selected,inference,True)),
        ]
        for label,path,args,env in cases:
            mf.console_print(f'EA diagnostic {family}: {label}')
            try:
                output=self.command([executable,'ea','check',path,*args],env=env,timeout=90)
                mf.console_print(f'EA diagnostic PASS: {label}\n{output.strip()}')
            except Exception as error:mf.console_print(f'EA diagnostic FAIL: {label}: {error}')

    def native(self,root):
        suffix='.exe' if self.windows else '';binary=root/'bin';library=root/('bin' if self.windows else 'lib')
        clean=self.env.copy()
        if self.windows:
            system=Path(os.environ['SystemRoot']);clean['PATH']=os.pathsep.join(map(str,[binary,system/'System32',system]))
        else:clean['PATH']='/usr/bin:/bin'
        self.command([sys.executable,'-X','utf8','-I',ROOT/'tools/verify_cpp_versions.py','--runtime',root,
                      '--lock',self.output/'verification.lock.json','--output',self.output/'installed-binaries.json',
                      *(['--example-root', self.managed_user] if self.windows else [])],env=clean)
        for name in ('mt5sim-cpp','mt5sim-gui','mt5-inference-cli'):
            installed_version(self.command([binary/(name+suffix),'--version'],env=clean),self.lock['version'])
        self.command([binary/('mt5sim-gui'+suffix),'--help'],env=clean)
        paths = mf.inference_paths(root, self.lock, self.windows)
        expert_dir=mf.workspace.path(self.lock,self.managed_user,'experts') if self.windows else binary/'eas'
        model_ea=expert_dir/('model_inference_ea.dll' if self.windows else 'model_inference_ea.so')
        managed=mf.managed_layout(self.lock)
        for family, inference in paths.items():
            info = self.command([binary/('mt5-inference-cli'+suffix),'--library',inference,'--info'],
                                env=mf.inference_environment(clean, inference, self.windows))
            mf.verify_inference_info(info, family)
            if managed:
                selected={**clean,'MARKETFORGE_INFERENCE_BACKEND':family}
                path_info=self.command([binary/('mt5sim-cpp'+suffix),'--marketforge-paths'],env=selected)
                mf.verify_managed_paths(root,self.managed_user,path_info,family,lock=self.lock)
                self.native_ea_check(root,model_ea,family,inference,selected)
        if managed:
            executable=binary/('mt5sim-cpp'+suffix)
            self.command([executable,'ea','check',model_ea,
                          '--library-path',paths['lightgbm'].parent,
                          '--library-path',paths['xgboost'].parent],env=clean,
                         expect_error='Select exactly one MarketForge inference backend')
            self.command([executable,'--marketforge-paths'],
                         env={**clean,'MARKETFORGE_INFERENCE_BACKEND':'unknown'},
                         expect_error='Invalid MARKETFORGE_INFERENCE_BACKEND')
            self.checked['inference_selection']=True
        self.evidence['inference_backends'] = list(paths)
        library = paths["lightgbm"].parent
        explicit_library=[] if managed else ['--library-path',library]
        clean = clean if managed else mf.inference_environment(clean, paths["lightgbm"], self.windows)
        modules=sorted(expert_dir.glob('*.dll' if self.windows else '*.so'))
        if not modules:raise ValueError('No packaged EAs')
        for module in modules:self.command([binary/('mt5sim-cpp'+suffix),'ea','check',module,*explicit_library],env=clean)
        data=self.output/'replay-data';store=restore_replay_fixture(self.installers,data/'store');report=self.output/'replay-report'
        self.command([binary/('mt5sim-cpp'+suffix),'run','--root-dir',data,'--market-data-dir',store,
            '--market-data-provider','dukascopy','--ea',model_ea,
            *explicit_library,'--symbol','EURUSD','--timeframe','M5','--ea-config','ModelDirectory='+str(ROOT/'cpp/fixtures/lightgbm'),
            '--start','05.01.2026','--end','10.01.2026','--output-dir',report],env=clean)
        result=mf.read(report/'report.json')
        if result.get('status')!='completed' or result.get('metrics',{}).get('trades',0)<=0:raise ValueError('Installed simulation did not trade')
        self.evidence['replay']={'status':result['status'],'trades':result['metrics']['trades'],'ea_modules':len(modules)}
        self.checked['native']=True
        if managed:
            self.checked['managed_layout']=True
            user=self.managed_user
            self.user_files.update({user/folder/'keep.txt':('keep '+folder+'\n').encode()
                                    for folder in mf.workspace.directories(self.lock)})
            for family in mf.INFERENCE_FAMILIES:
                self.user_files[mf.workspace.inference(self.lock,user,family)/'keep.txt']=b'keep user inference\n'
            for file,data in self.user_files.items():file.write_bytes(data)

    def python(self,root):
        config=mf.read(root/'python/distribution.json')
        managed=mf.managed_layout(self.lock)
        cache=self.managed_user if managed else self.legacy_user
        pointer=mf.workspace.environment_pointer(config,cache)
        target=Path(pointer.read_text(encoding='utf-8').strip())
        if not target.resolve().is_relative_to(mf.workspace.venv_directory(config,cache).resolve()):raise ValueError('Venv outside per-user installation')
        marker=mf.workspace.environment_marker(target);identity=mf.read(marker)
        expected_identity={'version':self.lock['version'],'lock_digest':mf.digest(self.lock),'python':self.lock['build']['tool_python'],'profile':'base'}
        if mf.dukascopy_record(self.lock):expected_identity['installation_root']=str(root.resolve())
        if identity!=expected_identity:
            raise ValueError('Incorrect installed environment identity')
        executable=target/('Scripts/python.exe' if self.windows else 'bin/python')
        self.command([executable,'-X','utf8','-I','-m','pip','--isolated','check'])
        code='import importlib.metadata as m,json,site,sys; assert sys.prefix!=sys.base_prefix and not site.ENABLE_USER_SITE; assert all(m.version(n)==sys.argv[2] for n in json.loads(sys.argv[1]))'
        self.command([executable,'-X','utf8','-I','-c',code,json.dumps([r['name'] for r in config['wheels']]),config['python_version']])
        self.cli(root,target,config)
        if mf.dukascopy_record(self.lock):self.dukascopy_common(executable,config,root)
        if (self.lock['build'].get('data_manager_qualification_source')=='component'
                and 'mt5-data-manager' not in config['entry_points']):
            raise ValueError('Missing required installed Data Manager entry point')
        if 'mt5-data-manager' in config['entry_points']:
            if self.windows:self.data_manager_launcher(root,target,cache)
            self.data_manager_gui(executable,config,root)
        if managed:
            self.terminal(root,target,cache,config)
            if self.windows and mf.dukascopy_record(self.lock):
                phase='upgrade' if 'upgrade' in self.evidence.get('payloads',{}) else 'fresh'
                self.windows_python_doctor(root,cache,phase,target)
            # Check the immutable program files immediately after exercising
            # the Python tools. A later reinstall could mask modified files;
            # uninstall must not hide runtime-generated program files either.
            if mf.verify_installed_payload(root,self.windows)!=self.evidence['installer']['payload_sha256']:
                raise ValueError('Installed payload inventory changed during Python qualification')
        self.checked['python']=True
        self.evidence['environment']={'path':str(target),'identity':identity,'entry_points':sorted(config['entry_points'])}
        snapshot=(marker,marker.read_bytes(),marker.stat().st_mtime_ns)
        self.venvs.append((target,snapshot))
        self.user_files[pointer]=pointer.read_bytes()
        return snapshot

    def cli(self,root,target,config):
        managed=mf.managed_layout(self.lock)
        phase='upgrade' if 'upgrade' in self.evidence.get('payloads',{}) else 'fresh'
        foreign=self.user/'foreign CLI environment'
        (foreign/'bin').mkdir(parents=True,exist_ok=True)
        env={**self.env,'VIRTUAL_ENV':str(foreign),'CONDA_PREFIX':str(foreign),
             **mf.workspace.environment(self.lock,foreign),
             'MT5_PROJECTS':str(foreign),'MT5SIM_FILES_ROOT':str(foreign),
             'MARKETFORGE_INSTALL_ROOT':str(foreign),'PYTHONPATH':str(foreign),
             'NODE_OPTIONS':'--marketforge-invalid-option','NPM_CONFIG_REGISTRY':'http://127.0.0.1:1',
             'QT_PLUGIN_PATH':str(foreign),'PATH':str(foreign/'bin')+os.pathsep+self.env.get('PATH',os.defpath)}
        caller=self.output/'CLI caller ü';caller.mkdir(exist_ok=True)
        commands={}
        for name in sorted(config['entry_points']):
            suffix=('.exe' if managed else '.cmd') if self.windows else ''
            launcher=root/'bin'/(name+suffix)
            for option in ('--version','--help'):
                args=[launcher,option]
                if self.windows and not managed:args=cmd_command(os.environ['ComSpec'],launcher,option)
                text=self.command(args,timeout=120,env=env if managed else self.env,cwd=caller)
                if option=='--version':installed_version(text,self.lock['version'])
                elif not text.strip():raise ValueError('Installed CLI returned empty help: '+name)
            commands[name]={'launcher':str(launcher),'version':self.lock['version'],'help':True}
        if not managed:return
        report={'commands':commands,'isolated_invocation':True}
        if mf.dukascopy_record(self.lock):
            name='mt5-download-dukascopy-ticks'
            launcher=root/'bin'/(name+('.exe' if self.windows else ''))
            if name not in commands:raise ValueError('Missing installed Dukascopy CLI')
            # Exercise the compatibility CMD once. The native EXE is primary.
            if self.windows:
                compat=root/'bin'/(name+'.cmd')
                installed_version(self.command(cmd_command(os.environ['ComSpec'],compat,'--version'),
                                               env=env,cwd=caller,timeout=120),self.lock['version'])
                report['windows_cmd_compatible']=True
            # A disposable data root cannot reuse the real venv pointer.
            with tempfile.TemporaryDirectory(prefix='CLI foreign root ü ',dir=self.output) as directory:
                other=Path(directory);other_env={**env,'MARKETFORGE_HOME':str(other)}
                self.command([launcher,'--version'],env=other_env,cwd=caller,timeout=60,
                             expect_error='Python tools are not configured')
                pointer=mf.workspace.environment_pointer(config,other)
                pointer.parent.mkdir(parents=True,exist_ok=True)
                pointer.write_text(str(target)+'\n',encoding='utf-8')
                self.command([launcher,'--version'],env=other_env,cwd=caller,timeout=60,
                             expect_error='Environment pointer escaped its installation')
            report.update(missing_pointer_rejected=True,foreign_pointer_rejected=True)
        self.evidence.setdefault('cli_phases',{})[phase]=report
        self.checked['cli']=True

    def terminal(self,root,target,cache,config):
        platform='windows' if self.windows else 'linux'
        private=self.evidence.get('installer',{}).get('private_runtime')
        phase='upgrade' if 'upgrade' in self.evidence.get('payloads',{}) else 'fresh'
        # Inject development settings deliberately, even on a clean runner.
        foreign=self.user/'foreign terminal environment'
        foreign.mkdir(exist_ok=True)
        for directory in (foreign/'bin',foreign/'Scripts'):
            directory.mkdir(exist_ok=True)
        env={**self.env,'VIRTUAL_ENV':str(foreign),'CONDA_PREFIX':str(foreign),
             'MT5SIM_RUNTIME_DATA_ROOT':str(foreign),'MT5SIM_FILES_ROOT':str(foreign),
             'MARKETFORGE_INSTALL_ROOT':str(foreign),'MARKETFORGE_SDK_ROOT':str(foreign),
             'NODE_OPTIONS':'--marketforge-invalid-option','NPM_CONFIG_REGISTRY':'http://127.0.0.1:1',
             'PYTHONPATH':str(foreign),'QT_PLUGIN_PATH':str(foreign),
             'PATH':str(foreign/'bin')+os.pathsep+self.env.get('PATH',os.defpath)}
        launcher=root/'bin'/('marketforge-terminal.cmd' if self.windows else 'marketforge-terminal')
        args=cmd_command(os.environ['ComSpec'],launcher,'-Check') if self.windows else [launcher,'--check']
        terminal=json.loads(self.command(args,env=env,timeout=120))
        mf.verify_terminal_report(terminal,platform,installation=root,user=cache,target=target,
                                  entry_points=config['entry_points'],private_runtime=private,lock=self.lock)
        for path in terminal['path_entries']:
            if Path(path).resolve().is_relative_to(foreign.resolve()):
                raise ValueError('Terminal retained a foreign environment PATH')
        self.evidence.setdefault('terminal_phases',{})[phase]=terminal
        if self.windows:
            args=cmd_command(os.environ['ComSpec'],root/'bin/marketforge-developer-terminal.cmd','-Check')
            developer=json.loads(self.command(args,env=env,timeout=180).splitlines()[-1])
            mf.verify_terminal_report(developer,platform,installation=root,user=cache,target=target,
                                      entry_points=config['entry_points'],private_runtime=private,developer=True,lock=self.lock)
            for path in developer['path_entries']:
                if Path(path).resolve().is_relative_to(foreign.resolve()):
                    raise ValueError('Developer Terminal retained a foreign environment PATH')
            self.evidence.setdefault('developer_terminal_phases',{})[phase]=developer
            self.checked['developer_compiler']=True
            self.checked['developer_terminal']=True
        self.checked['terminal']=True

    def dukascopy_common(self,executable,config,root):
        env={key:value for key,value in self.env.items() if key.upper() not in
             ('MARKETFORGE_INSTALL_ROOT','GH_TOKEN','GITHUB_TOKEN')}
        policy=self.lock['build'].get('dukascopy_qualification_source')
        component_owned=policy in mf.DUKASCOPY_COMPONENT_POLICIES
        source=self.dukascopy_test
        if not source.is_file():
            raise ValueError('Missing pinned Dukascopy qualification source; run fetch_dukascopy_qualification.py')

        def report_from(output,prefix):
            rows=[line[len(prefix):] for line in output.splitlines() if line.startswith(prefix)]
            if len(rows)!=1:raise ValueError('Missing unique installed Common/Dukascopy report: '+prefix)
            report=json.loads(rows[0])
            if not isinstance(report,dict):raise ValueError('Invalid Common/Dukascopy report')
            return report

        # Historical locks retain their original test recipe, fetched from the
        # frozen Suite commit. New releases execute the component-owned test.
        integration=ROOT/'tools/check_dukascopy.py' if component_owned else source
        output=self.command([executable,'-X','utf8','-I',integration,
                             '--root',root,'--package',self.lock['dukascopy_lock']['package'],
                             '--version',config['python_version']],env=env,timeout=180)
        report=report_from(output,'[DUKASCOPY_COMMON] ')
        if policy=='component-v2':
            mf.verify_dukascopy_integration(report,self.lock)
        if component_owned:
            node=root/'runtime/node'/('node.exe' if self.windows else 'node')
            output=self.command([executable,'-X','utf8','-I',source,'--node',node],env=env,timeout=180)
            component=report_from(output,'[DUKASCOPY_COMPONENT_TEST] ')
            if component.get('package')!=report.get('package'):
                raise ValueError('Common/Dukascopy component evidence conflicts with installation evidence')
            if policy=='component-v2':
                # command() raises on any nonzero exit. Component-specific
                # diagnostics remain in commands.log, not the release contract.
                report={'integration':report,'component_test':{
                    'source':mf.dukascopy_component_test_identity(self.lock),
                    'package':component['package'],'passed':True}}
            else:
                if (set(component)&set(report))-{'package'}:
                    raise ValueError('Common/Dukascopy component evidence conflicts with installation evidence')
                report.update(component)
        mf.verify_dukascopy_common(report,self.lock)
        phase='upgrade' if 'upgrade' in self.evidence.get('payloads',{}) else 'fresh'
        self.evidence.setdefault('dukascopy_common_phases',{})[phase]=report
        self.checked['dukascopy_common']=True

    def private_runtime(self,root,phase):
        """Check actual installed bytes and execute the real bundled CLI offline."""
        node_root=root/'runtime/node';duka_root=root/'runtime/dukascopy'
        node=mf.read(node_root/'runtime.json');duka=mf.read(duka_root/'runtime.json')
        identity=mf.private_runtime_identity(node,duka)
        expected=self.evidence['installer']['private_runtime']
        if identity!=expected:raise ValueError('Installed private runtime metadata differs from packaging')
        exe=node_root/('node.exe' if self.windows else 'node')
        cli=duka_root/duka['entry']
        if not cli.resolve().is_relative_to(duka_root.resolve()):raise ValueError('Private CLI escaped runtime')
        for directory in (node_root,duka_root):
            for file in directory.rglob('*'):
                if file.is_symlink() or (hasattr(file,'is_junction') and file.is_junction()):
                    raise ValueError('Linked installed private runtime file: '+str(file))
        actual={p.name:mf.file_sha256(p) for p in node_root.iterdir() if p.is_file() and p.name!='runtime.json'}
        if actual!=node['files'] or set(actual)!={exe.name,'LICENSE'}:
            raise ValueError('Installed private Node inventory mismatch')
        inventory=mf.read(duka_root/'SHA256SUMS.json')
        actual={p.relative_to(duka_root).as_posix():mf.file_sha256(p) for p in duka_root.rglob('*')
                if p.is_file() and p not in (duka_root/'runtime.json',duka_root/'SHA256SUMS.json')}
        if (actual!=inventory or mf.file_sha256(duka_root/'SHA256SUMS.json')!=duka['file_inventory_sha256']
                or actual.get('licenses.json')!=duka['license_inventory_sha256']
                or actual.get('package-lock.json')!=duka['package_lock_sha256']
                or mf.read(duka_root/'package-lock.json')!=self.lock['dukascopy_lock']['package_lock']):
            raise ValueError('Installed private downloader inventory mismatch')
        if any((root/'bin'/name).exists() for name in ('node','node.exe','npm','npm.cmd','npx','npx.cmd')):
            raise ValueError('Private runtime leaked into public bin')
        env={key:value for key,value in self.env.items() if not key.upper().startswith(('NODE_','NPM_'))}
        with tempfile.TemporaryDirectory(prefix='private-runtime-',dir=self.output) as directory:
            cwd=Path(directory);env['PATH']=str(cwd)
            probe=json.loads(self.command([exe,'-p','JSON.stringify({version:process.version,platform:process.platform,arch:process.arch})'],
                                          timeout=30,env=env,cwd=cwd))
            help_text=self.command([exe,cli,'--help'],timeout=60,env=env,cwd=cwd)
            if '--instrument' not in help_text or '--date-from' not in help_text:
                raise ValueError('Installed Dukascopy help lacks required options')
            if any(cwd.iterdir()):raise ValueError('Private CLI probe wrote unexpected files')
        report={'identity':identity,'node_probe':probe,'cli_help':True,'isolated_path':True}
        mf.verify_private_runtime_probe(report,expected,'windows' if self.windows else 'linux')
        self.evidence.setdefault('private_runtime_phases',{})[phase]=report
        self.checked['private_runtime']=True

    def windows_python_doctor(self,root,cache,phase,target=None):
        """Use registration, never MARKETFORGE_HOME, for the installed diagnostic."""
        env={k:v for k,v in self.env.items() if k.upper()!='MARKETFORGE_HOME'}
        config=mf.read(root/'python/distribution.json')
        pointer=mf.workspace.environment_pointer(config,cache)
        launcher=root/'bin/marketforge-python-doctor.cmd'
        before=pointer.read_bytes() if pointer.is_file() else None
        report=json.loads(self.command(cmd_command(os.environ['ComSpec'],launcher,'-Python '+subprocess.list2cmdline([sys.executable])),
                                       env=env,timeout=120))
        for name,path in [('installation_root',root),('data_root',cache),('environment_pointer',pointer)]:
            if Path(report[name]).resolve()!=path.resolve():raise ValueError('Wrong registered doctor path: '+name)
        if (report['version']!=config['version'] or report['configured']!=(target is not None)
                or report['status']!=('configured' if target is not None else 'not_configured')
                or (target is not None and Path(report['environment']).resolve()!=target.resolve())
                or (target is None and report['environment'] is not None)):
            raise ValueError('Wrong installed Python doctor status')
        after=pointer.read_bytes() if pointer.is_file() else None
        if before!=after:raise ValueError('Python doctor modified environment selection')
        if target is None:
            # The registered custom root is empty of Python state. No fallback
            # to the previously configured default data directory is allowed.
            self.command([root/'bin/mt5-download-dukascopy-ticks.exe','--version'],
                         env=env,timeout=60,expect_error='Python tools are not configured')
            self.command(cmd_command(os.environ['ComSpec'],root/'bin/marketforge-terminal.cmd',
                                     '-Check -Python '+subprocess.list2cmdline([sys.executable])),
                         env=env,timeout=60,expect_error='Python tools are not configured')
            if 'mt5-data-manager' in config['entry_points']:
                directory=mf.workspace.data_manager_logs(self.lock,cache)
                before_logs=set(directory.glob('launcher-*.log'))
                result=subprocess.run([root/'bin/marketforge-data-manager-gui.exe','--check'],
                                      env=env,cwd=self.output,timeout=60)
                logs=set(directory.glob('launcher-*.log'))-before_logs
                if (result.returncode==0 or len(logs)!=1 or
                        'Python tools are not configured' not in next(iter(logs)).read_text(encoding='utf-8')):
                    raise ValueError('Data Manager did not reject missing registered environment')
            if pointer.exists():raise ValueError('Native-only launch created Python state')
            report['missing_setup_rejected']=True
        self.evidence.setdefault('windows_doctor_phases',{})[phase]=report

    def data_manager_launcher(self,root,target,cache):
        """Exercise the actual shortcut executable with no console or system Python."""
        directory=mf.workspace.data_manager_logs(self.lock,cache)
        before=set(directory.glob('launcher-*.log'))
        try:
            foreign=self.user/'foreign GUI environment'
            self.command([root/'bin/marketforge-data-manager-gui.exe','--check'],timeout=120,
                         env={**self.env,'VIRTUAL_ENV':str(foreign),'NODE_OPTIONS':'--marketforge-invalid-option',
                              'QT_PLUGIN_PATH':str(foreign),'PYTHONPATH':str(foreign)})
        finally:
            logs=sorted(set(directory.glob('launcher-*.log'))-before)
            for log in logs:
                mf.console_print(log.read_text(encoding='utf-8',errors='replace')[-8000:])
        if len(logs)!=1:raise ValueError('Missing unique Data Manager launcher log')
        prefix='[DATA_MANAGER_LAUNCHER] '
        rows=[line[len(prefix):] for line in logs[0].read_text(encoding='utf-8').splitlines() if line.startswith(prefix)]
        if len(rows)!=1:raise ValueError('Missing Data Manager launcher probe')
        report=json.loads(rows[0])
        for name,path in [('prefix',target),('root',cache),('store',mf.workspace.path(self.lock,cache,'market_store')),
                          ('cwd',cache),('executable',target/'Scripts/pythonw.exe')]:
            if Path(report[name]).resolve()!=path.resolve():raise ValueError('Wrong Data Manager launcher '+name)
        if (report['console'] is not False or report['entry']!='mt5-data-manager'
                or report.get('isolated') is not True or report.get('lock_digest')!=mf.digest(self.lock)
                or Path(report['installation']).resolve()!=root.resolve()):
            raise ValueError('Data Manager launcher did not use the windowed entry point')

    def data_manager_gui(self,executable,config,root):
        # The installed wheel's component test creates and validates the data.
        # The Suite owns the disposable workspace, platform and consumer replay.
        env={key:value for key,value in self.env.items() if key.upper() not in
             ('GH_TOKEN','GITHUB_TOKEN','MARKETFORGE_INSTALL_ROOT')}
        env['QT_QPA_PLATFORM']='windows' if self.windows else 'xcb'
        suffix='.exe' if self.windows else ''
        expert_dir=mf.workspace.path(self.lock,self.managed_user,'experts') if self.windows else root/'bin/eas'
        ea=expert_dir/('demo_ea.dll' if self.windows else 'demo_ea.so')
        simulator=root/'bin'/('mt5sim-cpp'+suffix)
        source=self.data_manager_test
        if not source.is_file():
            raise ValueError('Missing pinned Data Manager qualification source')
        args=[executable,'-X','utf8','-I',source,'--version',config['python_version']]
        if not self.windows:args=['xvfb-run','-a',*args]

        def report_from(output,prefix):
            rows=[line[len(prefix):] for line in output.splitlines() if line.startswith(prefix)]
            if len(rows)!=1:raise ValueError('Missing unique Data Manager GUI report')
            report=json.loads(rows[0])
            if not isinstance(report,dict):raise ValueError('Invalid Data Manager GUI report')
            return report

        platform='windows' if self.windows else 'linux'
        if self.lock['build'].get('data_manager_qualification_source')=='component':
            with tempfile.TemporaryDirectory(prefix='MarketForge data ü ') as name:
                workspace=Path(name).resolve()
                component=report_from(self.command([*args,'--root',workspace],env=env,timeout=300),
                                      '[DATA_MANAGER_COMPONENT_TEST] ')
                if component.get('common_version')!=config['python_version']:
                    raise ValueError('Wrong installed Data Manager component version')
                scenario=component.get('scenario')
                store=validate_handoff(workspace,scenario)
                expected={key:scenario[key] for key in ('ticks','bars')}
                # Use the same data produced by the installed Python GUI; no
                # alternate fixture or regeneration is permitted here.
                native=data_manager_replay(simulator,ea,workspace,store,scenario,command=self.command,env=env,lock=self.lock)
                report={'gui':component.get('gui'),'component_test':{
                    'source':mf.data_manager_component_test_identity(self.lock),
                    'common_version':component['common_version'],'passed':True},
                    'integration':{'expected':expected,'replay':native}}
        else:
            # Preserve the frozen historical recipe and evidence contract.
            report=report_from(self.command([*args,'--simulator',simulator,'--ea',ea],env=env,timeout=300),
                               '[DATA_MANAGER_GUI] ')
        mf.verify_data_manager_gui(report,platform,self.lock)
        if self.lock['build'].get('data_manager_qualification_source')=='component':
            phase='upgrade' if 'upgrade' in self.evidence.get('payloads',{}) else 'fresh'
            self.evidence.setdefault('data_manager_gui_phases',{})[phase]=report
        else:
            self.evidence['data_manager_gui']=report
        self.checked['data_manager_gui']=True

    def uninstall(self,version):
        root=self.root(version)
        if self.windows:
            exe=root/'Uninstall.exe'
            if not exe.is_file():
                # A failed installer preflight must not be reported as installed.
                self.registration(root,version,False);self.pending.pop(version,None);return
            self.command(nsis_command(exe,['/S'],root,uninstall=True))
        else:self.command(['sudo','-n','apt-get','remove','-y','marketforge-suite'])
        self.registration(root,version,False)
        if any((root/'bin'/(n+('.exe' if self.windows else ''))).exists() for n in ('mt5sim-cpp','mt5sim-gui','mt5-inference-cli')):
            raise ValueError('Uninstall left delivered native executables')
        if not self.windows:
            public=self.public_files.get(version,[Path('/usr/bin/mt5sim-cpp'),Path('/usr/bin/marketforge-terminal'),
                                                Path('/usr/share/applications/marketforge.desktop'),
                                                Path('/usr/share/applications/marketforge-terminal.desktop'),
                                                Path('/usr/share/applications/marketforge-data-manager.desktop'),
                                                Path('/usr/share/icons/hicolor/scalable/apps/marketforge-data-manager.svg')])
            if any(path.exists() or path.is_symlink() for path in public):
                raise ValueError('DEB uninstall left launchers/desktop entry')
        if version==self.lock['version'] and mf.managed_layout(self.lock):
            # NSIS _?= executes in-place; unlike normal interactive uninstall
            # it cannot delete its own image while running. Only that generated
            # file may remain, and the harness removes it after process exit.
            leftover=root/'Uninstall.exe'
            remaining=[p for p in root.rglob('*') if (p.is_file() or p.is_symlink())
                       and not (self.windows and p==leftover)]
            if remaining:raise ValueError('Uninstall left application payload: '+str(remaining[:5]))
            if self.windows and leftover.exists():leftover.unlink()
            if self.windows and root.is_dir():root.rmdir()
        self.pending.pop(version,None)

    def retained(self):
        if self.sentinel.read_text()!='preserve user data\n':raise ValueError('Uninstall changed user data')
        for file,data in getattr(self,'user_files',{}).items():
            if not file.is_file() or file.read_bytes()!=data:raise ValueError('Uninstall changed managed user files')
        for target,(marker,data,_) in self.venvs:
            if not target.is_dir() or marker.read_bytes()!=data:raise ValueError('Uninstall changed user venv')
        self.checked['data_preserved']=True

    def payload(self,root,phase):
        if mf.managed_layout(self.lock):
            checksum=mf.verify_installed_payload(root,self.windows)
            phases=self.evidence.setdefault('payloads',{})
            if checksum!=self.evidence['installer']['payload_sha256']:
                raise ValueError('Installed payload inventory changed between phases')
            phases[phase]=checksum
            self.checked['payload_integrity']=True
            if mf.dukascopy_record(self.lock):self.private_runtime(root,phase)

    def development_retained(self):
        if not mf.managed_layout(self.lock):return
        for file,data in self.development_files.items():
            if not file.is_file() or file.read_bytes()!=data:
                raise ValueError('Development files changed: '+str(file))
        for root in (self.user/'Exchange',self.user/'.mtsim',self.user/'Projects'):
            for path in root.rglob('*'):
                if path not in self.development_tree:
                    raise ValueError('Installed application wrote to development directory: '+str(path))
        self.checked['development_isolation']=True

    def upgrade_profile(self):
        # A separate new profile prevents a previously created v1.1 venv
        # from hiding an upgrade defect. Keep all fresh-install data intact.
        home=self.user/'Upgrade profile ü';home.mkdir()
        self.env['HOME']=str(home)
        self.env['LOCALAPPDATA' if self.windows else 'XDG_DATA_HOME']=str(home)
        self.env['XDG_CONFIG_HOME']=str(home/'xdg-config')
        self.env['XDG_CACHE_HOME']=str(home/'xdg-cache')
        self.managed_user=home/('MarketForge' if self.windows else '.marketforge')
        self.legacy_user=home/('MarketForge' if self.windows else 'marketforge')

    def preserve_legacy(self,root,version):
        config=mf.read(root/'python/distribution.json')
        managed=config.get('runtime_layout')==mf.MANAGED_LAYOUT
        cache=self.managed_user if managed else self.legacy_user
        pointer=mf.workspace.environment_pointer(config,cache)
        target=Path(pointer.read_text(encoding='utf-8').strip())
        if not target.resolve().is_relative_to(mf.workspace.venv_directory(config,cache).resolve()):
            raise ValueError('Previous venv outside expected installation')
        marker=mf.workspace.environment_marker(target)
        identity=mf.read(marker)
        if identity.get('version')!=version or identity.get('lock_digest')!=config['lock_digest']:
            raise ValueError('Wrong previous Python environment identity')
        executable=target/('Scripts/python.exe' if self.windows else 'bin/python')
        if not executable.is_file():raise ValueError('Previous venv interpreter missing')
        self.venvs.append((target,(marker,marker.read_bytes(),marker.stat().st_mtime_ns)))
        self.user_files[pointer]=pointer.read_bytes()
        sentinel=cache/'before-upgrade.txt';sentinel.write_bytes(b'previous user data\n')
        self.user_files[sentinel]=sentinel.read_bytes()

    def fresh_install(self):
        version=self.lock['version'];file=installer_file(self.installers,version,self.windows)
        if mf.managed_layout(self.lock):
            file,identity=mf.verify_installer_artifact(self.lock,self.installers,'windows' if self.windows else 'linux')
            self.evidence['installer']=identity
        # Start without an existing managed application or this verification's venv.
        if self.root(version).exists():raise ValueError('Verification needs a fresh application installation')
        if mf.managed_layout(self.lock):
            root=self.install(file,version,native_only=True)
            self.payload(root,'native_only')
            self.native_only(root)
            if self.windows:self.windows_distribution(root,self.managed_user)
        root=self.install(file,version);self.checked['fresh_install']=True
        self.payload(root,'fresh')
        return file,root

    def execute_native_diagnostics(self):
        if not self.windows:raise ValueError("Native installer diagnostics require Windows")
        _,root=self.fresh_install()
        self.native(root)

    def execute_upgrade_diagnostics(self):
        if not self.windows:raise ValueError('Upgrade diagnostics require Windows')
        version=self.lock['version'];old=self.evidence['upgrade_from']
        if not old:raise ValueError('Upgrade diagnostics require a previous release')
        file,identity=mf.verify_installer_artifact(self.lock,self.installers,'windows')
        self.evidence['installer']=identity
        previous=installer_file(self.installers/'previous-release',old,True)
        if self.root(version).exists() or self.root(old).exists():
            raise ValueError('Upgrade diagnostics require fresh application directories')
        self.verify_upgrade(file,version,previous=previous)

    def execute(self):
        version=self.lock['version'];file,root=self.fresh_install()
        self.native(root);snapshot=self.python(root)
        self.install(file,version)
        self.payload(root,'reinstall')
        marker,data,mtime=snapshot
        if marker.read_bytes()!=data or marker.stat().st_mtime_ns!=mtime:raise ValueError('Reinstall rebuilt an existing ready environment')
        installed_version(self.command([root/'bin'/('mt5sim-cpp.exe' if self.windows else 'mt5sim-cpp'),'--version']),version)
        self.checked['reinstall']=True
        self.uninstall(version);self.checked['uninstall']=True;self.retained();self.development_retained()
        if self.windows and mf.managed_layout(self.lock):
            custom=self.user/'Custom data ü'
            root=self.install(file,version,native_only=True,extra=('/DATAROOT='+str(custom),))
            self.windows_distribution(root,custom)
            self.payload(root,'custom_data_root')
            # Direct native invocation must honor registration, not the inherited
            # development MT5_ROOT or a launcher-provided MARKETFORGE_HOME.
            paths=self.command([root/'bin/mt5sim-cpp.exe','--marketforge-paths'])
            mf.verify_managed_paths(root,custom,paths,lock=self.lock)
            self.evidence['custom_data_root_gui']=self.windows_simulator_probe(root)
            if mf.dukascopy_record(self.lock):self.windows_python_doctor(root,custom,'custom_data_root')
            self.uninstall(version)
            if not (mf.workspace.path(self.lock,custom,'experts')).is_dir():raise ValueError('Custom data removed during uninstall')
            self.checked['custom_data_root']=True
            # Fresh independent roots: retained examples must not mask exclusions.
            for label,flags,selected in (
                ('none',('/NOEXAMPLES',),()),
                ('experts',('/NOINDICATORS','/NOINFERENCES'),(mf.workspace.name(self.lock,'experts'),)),
                ('indicators',('/NOEXPERTS','/NOINFERENCES'),(mf.workspace.name(self.lock,'indicators'),)),
                ('inferences',('/NOEXPERTS','/NOINDICATORS'),(mf.workspace.name(self.lock,'inferences'),)),
            ):
                data=self.user/('Examples selection '+label)
                root=self.install(file,version,native_only=True,extra=('/DATAROOT='+str(data),*flags))
                self.windows_distribution(root,data,selected)
                mf.verify_installed_payload(root)
                markers={}
                for name in (mf.workspace.name(self.lock,key) for key in ('experts','indicators','inferences')):
                    for filename in ('user-module.cpp','user-module.dll'):
                        path=data/name/filename
                        path.write_bytes(b'user-owned module\n')
                        markers[path]=path.read_bytes()
                self.install(file,version,native_only=True,extra=('/DATAROOT='+str(data),*flags))
                self.uninstall(version)
                if any(not p.is_file() or p.read_bytes()!=content for p,content in markers.items()):
                    raise ValueError('User module changed during reinstall/uninstall: '+label)
            self.checked['example_selection']=True

        self.verify_upgrade(file,version)

    def verify_upgrade(self,file,version,previous=None):
        old=self.evidence['upgrade_from']
        if old:
            folder=self.output/'previous'
            if previous is None:
                folder.mkdir()
                pattern=f'marketforge-{old}-windows-x64-setup.exe' if self.windows else f'marketforge-suite_{old[1:]}_amd64.deb'
                self.command(['gh','release','download',old,'--repo',os.environ['GITHUB_REPOSITORY'],'--pattern',pattern,'--dir',folder])
                previous=installer_file(folder,old,self.windows)
            if mf.managed_layout(self.lock):self.upgrade_profile()
            self.evidence['previous_installer']={'file':previous.name,'sha256':mf.file_sha256(previous)}
            old_root=self.install(previous,old)
            if mf.managed_layout(self.lock):self.preserve_legacy(old_root,old)
            root=self.install(file,version)
            self.payload(root,'upgrade')
            if mf.managed_layout(self.lock):
                if not self.windows and old_root!=root and (old_root/'bin/mt5sim-cpp').exists():
                    raise ValueError('Upgrade retained previous DEB executable')
                if self.windows:self.registration(old_root,old,True)
                self.retained()
                self.checked['upgrade_data_preserved']=True
            installed_version(self.command([root/'bin'/('mt5sim-cpp.exe' if self.windows else 'mt5sim-cpp'),'--version']),version)
            self.python(root);self.checked['upgrade']=True
            self.uninstall(version)
            if self.windows:
                # Reinstall with explicit removal after verifying parallel installation.
                root=self.install(file,version,extra=('/REMOVEOLD',))
                self.registration(old_root,old,False)
                if (old_root/'bin/mt5sim-cpp.exe').exists():raise ValueError('Old executable retained after REMOVEOLD')
                self.pending.pop(old,None)
                self.retained()
                self.checked['remove_old']=True
                self.uninstall(version)
            else:self.pending.pop(old,None) # Debian replaced this older package.
            self.retained();self.development_retained()
            if folder.exists():shutil.rmtree(folder)
        else:self.checked['upgrade']='not_tested_no_previous_version'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock',type=Path,default=ROOT/'.marketforge/lock.json')
    parser.add_argument('--installers',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--execute',action='store_true')
    modes=parser.add_mutually_exclusive_group()
    modes.add_argument('--diagnose-native',action='store_true',help='Run only Windows fresh installation and native checks; never produce successful release evidence')
    modes.add_argument('--diagnose-upgrade',action='store_true',help='Run only the existing Windows upgrade and REMOVEOLD; never produce successful release evidence')
    args=parser.parse_args();lock=mf.validate(mf.read(args.lock),locked=True)
    if (args.diagnose_native or args.diagnose_upgrade) and (not args.execute or sys.platform!='win32'):parser.error('diagnostics require --execute on Windows')
    if not args.execute:
        print(json.dumps({'version':lock['version'],'runner':lock['build']['windows_runner' if sys.platform=='win32' else 'linux_runner'],
                          'checks':REQUIRED+(("native_only_gui","terminal","default_user_root","development_isolation","payload_integrity","desktop_gui","inference_selection","upgrade_data_preserved") if mf.managed_layout(lock) else ())+ (('private_runtime','dukascopy_common') if mf.dukascopy_record(lock) else ()),'upgrade_from':lock.get('verification',{}).get('upgrade_from'),'execute':False},indent=2));return
    if os.environ.get('GITHUB_ACTIONS')!='true' or os.environ.get('RUNNER_ENVIRONMENT')!='github-hosted':
        raise ValueError('--execute is restricted to disposable GitHub-hosted runners')
    if f'{sys.version_info.major}.{sys.version_info.minor}'!=lock['build']['tool_python']:
        raise ValueError('Use the manifest build.tool_python for installation verification')
    mf.workspace.layout(lock, required=True)
    output=args.output.resolve()
    if output.exists():raise ValueError('Use a NEW verification output directory')
    output.mkdir(parents=True);verification=Verification(lock,args.installers.resolve(),output);success=False
    try:
        if args.diagnose_native or args.diagnose_upgrade:
            verification.evidence['diagnostics_only']=True
            verification.evidence['diagnostic_mode']='upgrade' if args.diagnose_upgrade else 'native'
            if args.diagnose_upgrade:verification.execute_upgrade_diagnostics()
            else:verification.execute_native_diagnostics()
            print("Diagnostics completed; no release qualification evidence is produced",flush=True)
        else:verification.execute();success=True
    except BaseException:
        verification.evidence['error']=traceback.format_exc();raise
    finally:
        cleanup=[]
        for version in list(verification.pending)[::-1]:
            try:verification.uninstall(version)
            except Exception:cleanup.append(traceback.format_exc())
        # Retain diagnostics and clean disposable data without masking the primary failure.
        try:
            for index,file in enumerate(verification.user.rglob('*-setup.log')):
                shutil.copy2(file,output/f'python-setup-{index}.log')
        except Exception:cleanup.append(traceback.format_exc())
        for path in (verification.user,output/'previous'):
            try:
                if path.exists():remove_test_tree(path,verification.windows)
            except Exception:cleanup.append(traceback.format_exc())
        if cleanup:verification.evidence['cleanup_errors']=cleanup;success=False
        verification.evidence['success']=success
        mf.write(output/'installation.json',verification.evidence)
        report={'success':success,'version':lock['version'],'lock_digest':mf.digest(lock)}
        mf.write(output/'summary.json',report);mf.write(output/'marketforge-versions.json',report)
        if cleanup and 'error' not in verification.evidence:
            raise RuntimeError('Installer cleanup failed; see installation.json')



if __name__=='__main__':main()
