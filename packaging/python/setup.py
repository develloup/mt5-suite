#!/usr/bin/env python3
"""Per-user Python environment for an installed MarketForge distribution."""
import argparse
import email.parser
import hashlib
import json
import os
from pathlib import Path
import platform
import re
import shutil
import struct
import subprocess
import sys
import sysconfig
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


def selected_environment(config):
    ptr=pointer(config)
    if not ptr.is_file():raise ValueError('Python tools are not configured. Run marketforge-python-setup first.')
    target=Path(ptr.read_text(encoding='utf-8').strip())
    if not target.is_absolute() or not target.resolve().is_relative_to(venv_root(config).resolve()):
        raise ValueError('Environment pointer escaped its installation')
    state=read(target/'marketforge-environment.json')
    if state.get('lock_digest')!=config['lock_digest'] or state.get('version')!=config['version']:
        raise ValueError('Environment belongs to another Suite baseline')
    return target


def run(root,config,entry,args):
    if entry not in config['entry_points']:raise ValueError('Unknown MarketForge entry point: '+entry)
    initialize_user(config)
    target=selected_environment(config)
    executable=target/('Scripts' if os.name=='nt' else 'bin')/(entry+('.exe' if os.name=='nt' else ''))
    return subprocess.call([str(executable),*args],env=clean_environment(config))


def terminal(root,config,check=False,developer=False):
    """Start an isolated, pre-activated shell without modifying user shell profiles."""
    if not managed(config):raise ValueError('MarketForge Terminal requires a managed installation')
    user=initialize_user(config)
    target=selected_environment(config)
    scripts=target/('Scripts' if os.name=='nt' else 'bin')
    python=scripts/('python.exe' if os.name=='nt' else 'python')
    if not python.is_file():raise ValueError('Python environment is incomplete. Run marketforge-python-setup.')
    env=clean_environment(config)
    for key_name in ('LD_LIBRARY_PATH','LD_PRELOAD','QT_PLUGIN_PATH','QT_QPA_PLATFORM_PLUGIN_PATH','QTDIR'):
        env.pop(key_name,None)
    old=os.environ.get('VIRTUAL_ENV')
    excluded={os.path.normcase(os.path.normpath(str(Path(old)/name))) for name in ('bin','Scripts')} if old else set()
    inherited=[p for p in env.get('PATH',os.defpath).split(os.pathsep)
               if p and os.path.normcase(os.path.normpath(p)) not in excluded]
    env['PATH']=os.pathsep.join([str(scripts),str(root/'bin'),*inherited])
    env['VIRTUAL_ENV']=str(target)
    env['VIRTUAL_ENV_PROMPT']='(MarketForge) '
    if os.name=='nt':env['NoDefaultCurrentDirectoryInExePath']='1'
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
        # Exercise PATH resolution and the environment of the actual venv.
        code=("import json,os,sys; print(json.dumps(dict(prefix=sys.prefix,"
              "virtual_env=os.environ.get('VIRTUAL_ENV'),cwd=os.getcwd(),"
              "root=os.environ.get('MT5_ROOT'),store=os.environ.get('MT5_STORE'),"
              "models=os.environ.get('MT5_MODELS_ROOT'),sdk=os.environ.get('MARKETFORGE_SDK_ROOT'),isolated=sys.prefix!=sys.base_prefix)))")
        selected=shutil.which('python.exe' if os.name=='nt' else 'python',path=env['PATH'])
        if not selected or os.path.normcase(os.path.abspath(selected))!=os.path.normcase(os.path.abspath(python)):raise ValueError('Terminal PATH does not select the configured Python')
        if developer:
            # Run the same initialization as the interactive shell, in the
            # same cmd process as the probe. Keep stdout machine-readable.
            env['MF_DEVELOPER_PROBE']=str(root/'python/developer_probe.py')
            cmd=Path(os.environ['SystemRoot'])/'System32/cmd.exe'
            args=subprocess.list2cmdline([str(cmd),'/d','/c'])+' call "%MF_DEVELOPER_INIT%" 1>&2 && python.exe -X utf8 -I "%MF_DEVELOPER_PROBE%"'
            return subprocess.call(args,cwd=user,env=env)
        return subprocess.call([str(python),'-X','utf8','-I','-c',code],cwd=user,env=env)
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


def external_runtime_status(lock):
    """Report optional external tools without installing or executing them."""
    result = {}
    for component, entry in lock['components'].items():
        for name, runtime in entry.get('python_metadata', {}).get('external_runtime', {}).items():
            commands = {cmd: shutil.which(cmd) for cmd in runtime['commands']}
            result[component + '/' + name] = {
                'package': runtime['package'], 'commands': commands,
                'commands_available': all(commands.values()),
                'package_verified': False,
            }
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[1])
    sub=parser.add_subparsers(dest='command',required=True)
    install=sub.add_parser('setup');install.add_argument('--profile',choices=('base','full'),default='base')
    sub.add_parser('doctor')
    shell=sub.add_parser('terminal');shell.add_argument('--check',action='store_true');shell.add_argument('--developer',action='store_true')
    launch=sub.add_parser('run');launch.add_argument('entry');launch.add_argument('arguments',nargs=argparse.REMAINDER)
    args=parser.parse_args();root=args.root.resolve();config=configuration(root)
    if args.command=='setup':setup(root,config,args.profile)
    elif args.command=='doctor':print(json.dumps({'version':config['version'],'python':sys.executable,'environment_pointer':str(pointer(config)),
                                                'configured':pointer(config).is_file(),
                                                'external_runtime':external_runtime_status(read(root/'suite.lock.json'))},indent=2))
    elif args.command=='terminal':return terminal(root,config,args.check,args.developer)
    else:return run(root,config,args.entry,args.arguments)
    return 0


if __name__=='__main__':
    try:sys.exit(main())
    except (ValueError,RuntimeError,OSError) as exc:print('MarketForge:',exc,file=sys.stderr);sys.exit(1)
