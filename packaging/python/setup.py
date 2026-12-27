#!/usr/bin/env python3
"""Per-user Python environment for an installed MarketForge distribution."""
import argparse
import contextlib
import importlib.metadata
import email.parser
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import site
import stat
import struct
import subprocess
import sys
import sysconfig
import traceback
import venv
import zipfile


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def digest(value):
    return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':')).encode()).hexdigest()


def normalize(name):
    return re.sub(r'[-_.]+','-',name).lower()


def configuration(root):
    config=read(root/'python/distribution.json')
    lock=read(root/'suite.lock.json')
    if config['version']!=lock['version'] or config['lock_digest']!=digest(lock) or config.get('runtime_layout')!=lock.get('runtime_layout'):
        raise ValueError('Installed Python configuration does not match Suite baseline')
    expected_duka=lock.get('build',{}).get('dukascopy_node') if config.get('runtime_layout')=='marketforge-v1' else None
    if config.get('dukascopy_node')!=expected_duka:
        raise ValueError('Installed Dukascopy configuration does not match Suite baseline')
    if platform.machine().lower() not in {'amd64','x86_64'} or sys.implementation.name!='cpython' or struct.calcsize('P')!=8 or sysconfig.get_config_var('Py_GIL_DISABLED'):
        raise ValueError('MarketForge requires standard 64-bit CPython (with GIL)')
    minor=f'{sys.version_info.major}.{sys.version_info.minor}'
    if minor not in config['supported_versions']:
        raise ValueError('Supported Python versions: '+', '.join(config['supported_versions']))
    return config


def managed(config):
    return config is not None and config.get('runtime_layout') == 'marketforge-v1'


def registered_data_root(config):
    if sys.platform != 'win32' or not config or not config.get('version'):
        return None
    import winreg
    key = r'Software\Microsoft\Windows\CurrentVersion\Uninstall\MarketForge-' + config['version']
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key, 0,
                            winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as handle:
            value, kind = winreg.QueryValueEx(handle, 'DataRoot')
            if kind != winreg.REG_SZ or not value:
                raise ValueError('Invalid registered MarketForge data root')
            return value
    except FileNotFoundError:
        return None


OUTPUT_DIRECTORIES = {
    'Logs': ('Installer', 'Simulator', 'DataManager', 'Download', 'Conversion',
             'Pipeline', 'Research', 'Orchestrator', 'Inference'),
    'Reports': ('Backtests', 'MarketData', 'Research', 'Training', 'Orchestrations'),
    'Output': ('Backtests', 'Datasets', 'Features', 'Predictions', 'Signals'),
}


def cache_root(config=None):
    if managed(config):
        override=os.environ.get('MARKETFORGE_HOME') or registered_data_root(config)
        if override:
            root=Path(override)
        elif sys.platform=='win32':
            local=os.environ.get('LOCALAPPDATA')
            if not local:raise ValueError('LOCALAPPDATA is required for a per-user installation')
            root=Path(local)/'MarketForge'
        else:
            root=Path.home()/'.marketforge'
        if not root.is_absolute():raise ValueError('MarketForge user root must be absolute')
        return root
    if sys.platform=='win32':
        local=os.environ.get('LOCALAPPDATA')
        if not local:raise ValueError('LOCALAPPDATA is required for a per-user installation')
        return Path(local)/'MarketForge'
    return Path(os.environ.get('XDG_DATA_HOME',str(Path.home()/'.local/share')))/'marketforge'


def initialize_user(config):
    root=cache_root(config)
    if managed(config):
        for name in ('Experts','Indicators','Libraries','MarketData','Models','Files','Output',
                     'Reports','Logs','History','Config','Runtime','Dukascopy','HistData',
                     'Inferences','Orchestrations','Benchmark'):
            (root/name).mkdir(parents=True,exist_ok=True)
        for category, names in OUTPUT_DIRECTORIES.items():
            for name in names:
                (root/category/name).mkdir(parents=True,exist_ok=True)
        for family in ('lightgbm','xgboost','catboost','pytorch'):
            (root/'Libraries/Inference'/family).mkdir(parents=True,exist_ok=True)
    return root


def key(config):
    return config['version']+'-'+config['lock_digest'][:16]


def venv_root(config):
    return cache_root(config)/('.venv' if managed(config) else 'venvs')/key(config)


def pointer(config):
    root=cache_root(config)
    if managed(config):root=root/'Config'
    return root/'installations'/key(config)/'python-env.txt'


def clean_environment(config=None):
    env={k:v for k,v in os.environ.items() if not k.startswith(('PYTHON','PIP_')) and k not in {'VIRTUAL_ENV','CONDA_PREFIX'}}
    env['PYTHONUTF8']='1'
    if managed(config):
        root=cache_root(config)
        env.update(MARKETFORGE_HOME=str(root),MT5_ROOT=str(root),MT5_STORE=str(root/'MarketData'),
                   MT5_MODELS_ROOT=str(root/'Models'), MT5_ORCHESTRATIONS_ROOT=str(root/'Orchestrations'),
                   MT5_LOGS_ROOT=str(root/'Logs'), MT5_REPORTS_ROOT=str(root/'Reports'),
                   MT5_OUTPUT_ROOT=str(root/'Output'), MT5_BENCHMARK_ROOT=str(root/'Benchmark'))
        env.pop('MT5_PROJECTS',None)
    return env


def launch_environment(root,config):
    env=clean_environment(config)
    if managed(config) and config.get('dukascopy_node'):
        env['MARKETFORGE_INSTALL_ROOT']=str(root.resolve())
    else:
        env.pop('MARKETFORGE_INSTALL_ROOT',None)
    return env


def command(args,log,config=None):
    with log.open('a',encoding='utf-8') as stream:
        stream.write('\n$ '+repr([str(x) for x in args])+'\n');stream.flush()
        result=subprocess.run([str(x) for x in args],stdout=stream,stderr=subprocess.STDOUT,env=clean_environment(config))
    if result.returncode:raise RuntimeError(f'Python setup failed (exit {result.returncode}); see {log}')


def wheel_contract(root,config):
    result=[]
    for record in config['wheels']:
        path=root/'python/wheels'/record['file']
        if hashlib.sha256(path.read_bytes()).hexdigest()!=record['sha256']:
            raise ValueError('Wheel checksum mismatch: '+path.name)
        with zipfile.ZipFile(path) as archive:
            metadata=[p for p in archive.namelist() if p.endswith('.dist-info/METADATA')]
            if len(metadata)!=1:raise ValueError('Invalid wheel metadata: '+path.name)
            data=email.parser.Parser().parsestr(archive.read(metadata[0]).decode('utf-8'))
        if data['Name']!=record['name'] or data['Version']!=config['python_version']:
            raise ValueError('Wheel name/version mismatch: '+path.name)
        result.append((path,record))
    expected={key for key,entry in read(root/'suite.lock.json')['components'].items() if entry['kind']=='python'}
    if {record['component'] for _,record in result}!=expected or len(result)!=len(expected):
        raise ValueError('The distribution must contain every own Python wheel exactly once')
    return result


def setup(root,config,profile):
    if os.name!='nt' and hasattr(os,'geteuid') and os.geteuid()==0:
        raise ValueError('Run Python setup as your normal user, without sudo')
    wheels=wheel_contract(root,config)
    minor=f'{sys.version_info.major}.{sys.version_info.minor}'
    user=initialize_user(config)
    parent=venv_root(config);parent.mkdir(parents=True,exist_ok=True)
    target=parent/(minor+'-'+profile)
    identity={'version':config['version'],'lock_digest':config['lock_digest'],'python':minor,'profile':profile}
    if managed(config) and config.get('dukascopy_node'):identity['installation_root']=str(root.resolve())
    marker=target/'marketforge-environment.json';lockfile=parent/(minor+'-'+profile+'.creating')
    python=target/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
    ptr=pointer(config)
    if marker.is_file() and read(marker)==identity and python.is_file():
        ptr.parent.mkdir(parents=True,exist_ok=True);ptr.write_text(str(target)+'\n',encoding='utf-8')
        print('MarketForge Python ready:',target);return target
    if target.exists():raise ValueError(f'Incomplete or foreign environment: {target}. Remove that directory explicitly and retry.')
    try: fd=os.open(lockfile,os.O_CREAT|os.O_EXCL|os.O_WRONLY,0o600)
    except FileExistsError:raise ValueError(f'Another setup is running, or left a stale setup lock: {lockfile}')
    os.close(fd)
    log_parent=user/'Logs/Python'/key(config) if managed(config) else parent
    log_parent.mkdir(parents=True,exist_ok=True)
    log=log_parent/(minor+'-'+profile+'-setup.log')
    temporary=parent/(minor+'-'+profile+'-downloads')
    created=False
    try:
        if target.exists():raise ValueError('Environment was created concurrently; retry setup')
        created=True
        print('Creating a NEW per-user environment:',target,flush=True)
        venv.EnvBuilder(with_pip=True,system_site_packages=False,prompt="MarketForge").create(target)
        constraints=parent/(minor+'-'+profile+'-constraints.txt')
        cell='marketforge-python-'+config['runner']+'-'+minor+'-'+profile
        inventory=config['dependency_locks'].get(cell)
        if inventory is None:raise ValueError('Missing validated dependency inventory for '+cell)
        own={normalize(r['name']) for _,r in wheels};pins=[]
        for name,version in sorted(inventory.items()):
            if normalize(name) in own or normalize(name)=='pip':continue
            if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*',name) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._+!-]*',version):
                raise ValueError('Invalid dependency inventory')
            pins.append(name+'=='+version+'\n')
        constraints.write_text(''.join(pins),encoding='utf-8')
        base=[python,'-X','utf8','-I','-m','pip','--isolated','--no-cache-dir','--disable-pip-version-check']
        torch_constraint=parent/(minor+'-'+profile+'-torch.txt');torch_constraint.write_text('',encoding='utf-8')
        if config.get('torch',{}).get('variant')=='cpu' and any(normalize(n)=='torch' for n in inventory):
            temporary.mkdir()
            torch_version=next(v for n,v in inventory.items() if normalize(n)=='torch')
            command([*base,'download','--no-deps','--only-binary=:all:','--index-url','https://download.pytorch.org/whl/cpu',
                     '--dest',temporary,'torch=='+torch_version],log,config)
            found=list(temporary.glob('torch-*.whl'))
            if len(found)!=1:raise ValueError('Expected one compatible CPU Torch wheel')
            torch_constraint.write_text('torch @ '+found[0].resolve().as_uri()+'\n',encoding='utf-8')
        requirements=[]
        for path,record in wheels:
            extras=record['extras'][profile]
            requirements.append(record['name']+('['+','.join(extras)+']' if extras else '')+' @ '+path.resolve().as_uri())
        command([*base,'install','--only-binary=:all:','--constraint',constraints,'--constraint',torch_constraint,*requirements],log,config)
        command([*base,'check'],log,config)
        # Check installed entry points and own distribution versions inside the venv.
        check="import importlib.metadata as m,json,sys; x=json.loads(sys.argv[1]); assert all(m.version(n)==sys.argv[2] for n in x)"
        command([python,'-X','utf8','-I','-c',check,json.dumps([r['name'] for _,r in wheels]),config['python_version']],log,config)
        for entry in config['entry_points']:
            executable=target/('Scripts' if os.name=='nt' else 'bin')/(entry+('.exe' if os.name=='nt' else ''))
            result=subprocess.run([str(executable),'--version'],capture_output=True,text=True,encoding='utf-8',env=clean_environment(config))
            if result.returncode or result.stdout.strip()!=config['version']:raise ValueError('Installed CLI version mismatch: '+entry)
        marker.write_text(json.dumps(identity,indent=2)+'\n',encoding='utf-8')
        ptr.parent.mkdir(parents=True,exist_ok=True);ptr.write_text(str(target)+'\n',encoding='utf-8')
        print('MarketForge Python ready:',target);return target
    except BaseException:
        if created and target.exists():shutil.rmtree(target)
        raise
    finally:
        if temporary.exists():shutil.rmtree(temporary)
        lockfile.unlink(missing_ok=True)


def reject_windows_reparse(path,parent):
    if os.name!='nt':return
    path=Path(os.path.abspath(path));parent=Path(os.path.abspath(parent))
    while path!=parent and path.is_relative_to(parent):
        if path.lstat().st_file_attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT:
            raise ValueError('Environment pointer escaped its installation through a reparse point')
        path=path.parent


def selected_environment(config,root=None):
    ptr=pointer(config)
    if not ptr.is_file():raise ValueError('Python tools are not configured. Run marketforge-python-setup first.')
    reject_windows_reparse(ptr,cache_root(config))
    target=Path(ptr.read_text(encoding='utf-8').strip())
    if (not target.is_absolute() or target.resolve()==venv_root(config).resolve()
            or not target.resolve().is_relative_to(venv_root(config).resolve())):
        raise ValueError('Environment pointer escaped its installation')
    reject_windows_reparse(target,cache_root(config))
    reject_windows_reparse(target/'marketforge-environment.json',target)
    state=read(target/'marketforge-environment.json')
    if not isinstance(state,dict):raise ValueError('Invalid Python environment identity')
    if state.get('lock_digest')!=config['lock_digest'] or state.get('version')!=config['version']:
        raise ValueError('Environment belongs to another Suite baseline')
    if root is not None and managed(config) and config.get('dukascopy_node'):
        recorded=state.get('installation_root')
        if not isinstance(recorded,str) or not Path(recorded).is_absolute() or Path(recorded).resolve()!=root.resolve():
            raise ValueError('Python environment belongs to another installation directory; run marketforge-python-setup')
    return target


def command_path_identity(path):
    # Windows 8.3 names and junctions can refer to the same directory.
    # Linux must retain the selected venv's Python symlink, not resolve it
    # to the system interpreter.
    path=os.path.realpath(path) if os.name=='nt' else os.path.abspath(path)
    return os.path.normcase(path)


def cli_environment(root,config,target,user,entry):
    """Reuse terminal isolation without changing the caller's working directory."""
    env=terminal_environment(root,config,target,user)
    # A Python Qt GUI must not search native simulator Qt DLLs.
    if entry=='mt5-data-manager' and os.name=='nt':
        native=command_path_identity(root/'bin')
        env['PATH']=os.pathsep.join(part for part in env['PATH'].split(os.pathsep)
                                    if command_path_identity(part)!=native)
    return env


def run(root,config,entry,args):
    if entry not in config['entry_points']:raise ValueError('Unknown MarketForge entry point: '+entry)
    user=initialize_user(config)
    target=selected_environment(config,root)
    scripts=target/('Scripts' if os.name=='nt' else 'bin')
    if not managed(config):
        executable=scripts/(entry+('.exe' if os.name=='nt' else ''))
        return subprocess.call([str(executable),*args],env=launch_environment(root,config))
    python=scripts/('python.exe' if os.name=='nt' else 'python')
    if not python.is_file():raise ValueError('Python environment is incomplete. Run marketforge-python-setup.')
    reject_windows_reparse(python,target)
    # The same venv-side dispatcher is used by the native Windows launcher.
    command=[str(python),'-X','utf8','-I',str(root/'python/setup.py'),'--root',str(root),'dispatch',entry,'--',*args]
    env=cli_environment(root,config,target,user,entry)
    if os.name!='nt':
        # Replace the bootstrap process so SIGINT/exit status belong directly
        # to the actual venv CLI, rather than a second Python parent.
        os.execve(command[0],command,env)
    return subprocess.call(command,env=env)


def dispatch(root,config,entry,args):
    """Execute the validated installed wheel entry point in isolated Python."""
    if not managed(config):raise ValueError('Managed CLI dispatch requires a managed installation')
    if entry not in config['entry_points']:raise ValueError('Unknown MarketForge entry point: '+entry)
    target=selected_environment(config,root)
    if (Path(sys.prefix).resolve()!=target.resolve() or sys.prefix==sys.base_prefix
            or not sys.flags.isolated or site.ENABLE_USER_SITE):
        raise ValueError('CLI must use the configured isolated Python environment')
    user=initialize_user(config)
    env=cli_environment(root,config,target,user,entry)
    os.environ.clear();os.environ.update(env)
    sys.argv=[entry,*args]
    main=validated_entry_point(root,config,target,entry)
    return main()


def validated_entry_point(root,config,target,entry):
    """Validate own wheel identity before importing any application code."""
    try:distribution=importlib.metadata.distribution(config['entry_points'][entry])
    except importlib.metadata.PackageNotFoundError as exc:
        raise ValueError('Missing installed CLI distribution: '+entry) from exc
    if distribution.version!=config['python_version']:
        raise ValueError('Installed CLI distribution has another Suite version: '+entry)
    records=[record for record in config['wheels'] if normalize(record['name'])==normalize(config['entry_points'][entry])]
    if len(records)!=1:raise ValueError('CLI distribution is not an own wheel: '+entry)
    component=records[0]['component']
    marker='marketforge_build/'+component+'.json'
    files=[file for file in distribution.files or () if file.as_posix()==marker]
    if len(files)!=1:raise ValueError('Missing installed CLI build identity: '+entry)
    path=Path(distribution.locate_file(files[0])).resolve()
    if not path.is_relative_to(target.resolve()):raise ValueError('CLI build identity escaped selected venv')
    info=read(path);lock=read(root/'suite.lock.json')
    expected={'component':component,'commit':lock['components'][component]['commit'],
              'suite_commit':lock['suite_commit'],'version':config['version'],
              'python_version':config['python_version'],'lock_digest':config['lock_digest']}
    if any(info.get(key)!=value for key,value in expected.items()):
        raise ValueError('Installed CLI distribution belongs to another Suite baseline: '+entry)
    entries=distribution.entry_points.select(group='console_scripts',name=entry)
    if len(entries)!=1:raise ValueError('Missing or ambiguous installed CLI entry point: '+entry)
    main=next(iter(entries)).load()
    if not callable(main):raise ValueError('Installed CLI entry point is not callable: '+entry)
    return main


def gui(root, log_path, check=False):
    """Run the configured entry point inside the selected windowed interpreter."""
    with log_path.open('a', encoding='utf-8', buffering=1) as log, \
            contextlib.redirect_stdout(log), contextlib.redirect_stderr(log):
        try:
            config=configuration(root)
            user=initialize_user(config)
            target=selected_environment(config,root)
            if (Path(sys.prefix).resolve()!=target.resolve() or sys.prefix==sys.base_prefix
                    or not sys.flags.isolated or site.ENABLE_USER_SITE):
                raise ValueError('Data Manager must use the configured isolated Python environment')
            if os.name!='nt' or Path(sys.executable).name.lower()!='pythonw.exe':
                raise ValueError('Data Manager GUI launcher requires Windows pythonw.exe')
            import ctypes
            get_console=ctypes.windll.kernel32.GetConsoleWindow
            get_console.restype=ctypes.c_void_p
            if get_console():
                raise ValueError('Data Manager GUI launcher unexpectedly has a console')
            entry='mt5-data-manager'
            if entry not in config['entry_points']:
                raise ValueError('Data Manager is not included in this installation')
            env=cli_environment(root,config,target,user,entry)
            os.environ.clear();os.environ.update(env)
            os.chdir(user)
            sys.argv=[entry]
            if managed(config):
                main=validated_entry_point(root,config,target,entry)
            else:
                distribution=importlib.metadata.distribution(config['entry_points'][entry])
                entries=distribution.entry_points.select(group='console_scripts',name=entry)
                if len(entries)!=1:raise ValueError('Missing or ambiguous installed Data Manager entry point')
                main=next(iter(entries)).load()
                if not callable(main):raise ValueError('Data Manager entry point is not callable')
            if check:
                print('[DATA_MANAGER_LAUNCHER] '+json.dumps({'prefix':str(target),'root':str(user),
                      'store':os.environ.get('MT5_STORE'),'executable':sys.executable,'console':False,
                      'entry':entry,'cwd':os.getcwd(),'installation':str(root),
                      'lock_digest':config['lock_digest'],'isolated':bool(sys.flags.isolated and not site.ENABLE_USER_SITE)}),flush=True)
                return 0
            return main()
        except Exception:
            traceback.print_exc()
            return 1


def terminal_environment(root,config,target,user):
    """Build a child-only environment. Keep general system tools on PATH."""
    inherited=os.environ
    env=launch_environment(root,config)
    managed_paths={name:value for name,value in env.items()
                   if name in ('MT5_ROOT','MT5_STORE','MT5_MODELS_ROOT','MT5_ORCHESTRATIONS_ROOT',
                               'MT5_LOGS_ROOT','MT5_REPORTS_ROOT','MT5_OUTPUT_ROOT','MT5_BENCHMARK_ROOT')}
    blocked=('PYTHON','PIP_','NODE_','NPM_','MT5_','MT5SIM_','QT_','CONDA_','VIRTUAL_ENV','BASH_FUNC_',
             'VSCMD_','__VSCMD_','CMAKE_','VCPKG_','MF_DEVELOPER_','MF_MSVC_','MF_SELECTED_')
    exact={'LD_LIBRARY_PATH','LD_PRELOAD','LD_AUDIT','QTDIR','BASH_ENV','ENV','SHELLOPTS','BASHOPTS',
           'PROMPT_COMMAND','CDPATH','GLOBIGNORE','CC','CXX','INCLUDE','LIB','LIBPATH',
           'VCINSTALLDIR','VCTOOLSINSTALLDIR','VCTOOLSVERSION','VSINSTALLDIR','WINDOWSSDKDIR',
           'WINDOWSSDKVERSION','MARKETFORGE_SDK_ROOT','MF_TERMINAL_PROBE'}
    env={key:value for key,value in env.items()
         if not key.upper().startswith(blocked) and key.upper() not in exact}
    env.update(managed_paths, PYTHONUTF8='1', PYTHONNOUSERSITE='1',
               VIRTUAL_ENV=str(target),VIRTUAL_ENV_PROMPT='(MarketForge) ')
    env['MARKETFORGE_HOME']=str(user)

    norm=command_path_identity

    def inside(path,base):
        try:return os.path.commonpath((path,base))==base
        except ValueError:return False

    # These are known foreign workspaces/environments, not an arbitrary
    # blacklist of user tools. Never treat a filesystem root as a prefix.
    old_roots=[]
    for key,value in inherited.items():
        if (key.upper() in ('VIRTUAL_ENV','CONDA_PREFIX','MT5_ROOT','MT5_PROJECTS',
                            'MARKETFORGE_INSTALL_ROOT','MARKETFORGE_SDK_ROOT')
                or key.upper().startswith('CONDA_PREFIX_')):
            if value and os.path.isabs(value):
                old=norm(value)
                if old not in {norm(root),norm(user),norm(target)} and os.path.dirname(old)!=old:
                    old_roots.append(old)
    scripts=target/('Scripts' if os.name=='nt' else 'bin')
    # Never export the private Node directory or any current installation
    # subdirectory except the intended command directories.
    excluded=[*old_roots,norm(root/'runtime')]
    parts=[str(scripts),str(root/'bin')]
    seen={norm(part) for part in parts}
    for part in inherited.get('PATH',os.defpath).split(os.pathsep):
        if not part or not os.path.isabs(part):continue
        key=norm(part)
        if key in seen or any(inside(key,base) for base in excluded):continue
        seen.add(key);parts.append(part)
    env['PATH']=os.pathsep.join(parts)
    if os.name=='nt':
        env['NoDefaultCurrentDirectoryInExePath']='1'
        env['PATHEXT']='.COM;.EXE;.BAT;.CMD'
    return env


def terminal(root,config,check=False,developer=False):
    """Start an isolated, pre-activated shell without modifying user shell profiles."""
    if not managed(config):raise ValueError('MarketForge Terminal requires a managed installation')
    root=root.resolve()
    user=initialize_user(config)
    target=selected_environment(config,root)
    scripts=target/('Scripts' if os.name=='nt' else 'bin')
    python=scripts/('python.exe' if os.name=='nt' else 'python')
    if not python.is_file():raise ValueError('Python environment is incomplete. Run marketforge-python-setup.')
    reject_windows_reparse(python,target)
    env=terminal_environment(root,config,target,user)
    if developer:
        if os.name!='nt':raise ValueError('Developer Terminal is currently supported on Windows')
        sdk=root/'sdk'
        identity=read(sdk/'marketforge-sdk.json')
        if identity.get('version')!=config['version'] or identity.get('lock_digest')!=config['lock_digest']:
            raise ValueError('Installed SDK belongs to another Suite baseline')
        env['MARKETFORGE_SDK_ROOT']=str(sdk)
        env['CMAKE_PREFIX_PATH']=os.pathsep.join(map(str,(sdk,sdk/'dependencies')))
        env['MF_DEVELOPER_INIT']=str(root/'bin/marketforge-developer-init.cmd')
    else:
        env.pop('MARKETFORGE_SDK_ROOT',None)
    if check:
        # Run the same shell family and PATH as the interactive terminal.
        # The probe itself checks the installed venv, commands and private CLI.
        selected=shutil.which('python.exe' if os.name=='nt' else 'python',path=env['PATH'])
        if not selected or command_path_identity(selected)!=command_path_identity(python):
            raise ValueError('Terminal PATH does not select the configured Python')
        probe=root/'python/terminal_probe.py'
        if os.name=='nt':
            env['MF_TERMINAL_PROBE']=str(probe)
            cmd=Path(os.environ['SystemRoot'])/'System32/cmd.exe'
            args=subprocess.list2cmdline([str(cmd),'/d','/c'])
            if developer:args+=' call "%MF_DEVELOPER_INIT%" 1>&2 &&'
            args+=' python.exe -X utf8 -I "%MF_TERMINAL_PROBE%"'
            if developer:args+=' --developer'
        else:
            args=['/bin/bash','--noprofile','--norc','-c','exec python -X utf8 -I "$1"','marketforge-terminal',str(probe)]
        return subprocess.call(args,cwd=user,env=env)
    if os.name=='nt':
        env['PROMPT']='(MarketForge) $P$G'
        cmd=Path(os.environ['SystemRoot'])/'System32/cmd.exe'
        args=[str(cmd),'/d','/k']
        if developer:args=subprocess.list2cmdline(args)+' call "%MF_DEVELOPER_INIT%"'
    else:
        env['PS1']='(MarketForge) \\u@\\h:\\w\\$ '
        env.pop('BASH_ENV',None)
        env.pop('ENV',None)
        args=['/bin/bash','--noprofile','--norc','-i']
    print('MarketForge '+config['version']+' | '+str(user),flush=True)
    return subprocess.call(args,cwd=user,env=env)


def external_runtime_status(lock,root=None):
    """Report optional external tools without installing or executing them."""
    result = {}
    for component, entry in lock['components'].items():
        for name, runtime in entry.get('python_metadata', {}).get('external_runtime', {}).items():
            if root is not None and lock.get('runtime_layout')=='marketforge-v1' and lock.get('build',{}).get('dukascopy_node') and name=='dukascopy':
                base=root/'runtime/dukascopy'
                node=root/'runtime/node'/('node.exe' if os.name=='nt' else 'node')
                cli=None
                try:
                    record=read(base/'runtime.json')
                    candidate=(base/record['entry']).resolve()
                    if (record['package']==runtime['package'] and candidate.is_relative_to(base.resolve())
                            and candidate.is_file()):cli=str(candidate)
                except (OSError,ValueError,TypeError,KeyError):pass
                result[component+'/'+name]={'package':runtime['package'],'commands':{'node':str(node) if node.is_file() else None,'cli':cli},
                                                     'commands_available':node.is_file() and cli is not None,
                                                     'package_verified':False,'private':True}
                continue
            commands = {cmd: shutil.which(cmd) for cmd in runtime['commands']}
            result[component + '/' + name] = {
                'package': runtime['package'], 'commands': commands,
                'commands_available': all(commands.values()),
                'package_verified': False,
            }
    return result


def doctor_report(root,config):
    """Read-only diagnostic: distinguish a missing pointer from an invalid venv."""
    ptr=pointer(config)
    result={'version':config['version'],'python':sys.executable,'installation_root':str(root.resolve()),
            'data_root':str(cache_root(config)), 'environment_pointer':str(ptr),
            'configured':False,'environment':None,'status':'not_configured',
            'external_runtime':external_runtime_status(read(root/'suite.lock.json'),root)}
    if ptr.exists() or ptr.is_symlink():
        try:
            target=selected_environment(config,root)
            scripts=target/('Scripts' if os.name=='nt' else 'bin')
            python=scripts/('python.exe' if os.name=='nt' else 'python')
            if not python.is_file():raise ValueError('Python environment is incomplete')
            reject_windows_reparse(python,target)
            if os.name=='nt' and 'mt5-data-manager' in config['entry_points']:
                if not (scripts/'pythonw.exe').is_file():raise ValueError('Python windowed interpreter is missing')
                reject_windows_reparse(scripts/'pythonw.exe',target)
            result.update(configured=True,environment=str(target),status='configured')
        except (ValueError,OSError) as exc:
            result.update(status='invalid',error=str(exc))
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    sub=parser.add_subparsers(dest='command',required=True)
    install=sub.add_parser('setup');install.add_argument('--profile',choices=('base','full'),default='base')
    sub.add_parser('doctor')
    shell=sub.add_parser('terminal');shell.add_argument('--check',action='store_true');shell.add_argument('--developer',action='store_true')
    for name in ('run','dispatch'):
        launch=sub.add_parser(name);launch.add_argument('entry');launch.add_argument('arguments',nargs=argparse.REMAINDER)
    windowed=sub.add_parser('gui');windowed.add_argument('--log',type=Path,required=True);windowed.add_argument('--check',action='store_true')
    args=parser.parse_args();root=args.root.resolve()
    if args.command=='gui':return gui(root,args.log,args.check)
    config=configuration(root)
    if args.command=='setup':setup(root,config,args.profile)
    elif args.command=='doctor':print(json.dumps(doctor_report(root,config),indent=2))
    elif args.command=='terminal':return terminal(root,config,args.check,args.developer)
    elif args.command=='dispatch':return dispatch(root,config,args.entry,args.arguments)
    else:return run(root,config,args.entry,args.arguments)
    return 0


if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,RuntimeError,OSError) as exc:print('MarketForge:',exc,file=sys.stderr);sys.exit(1)
