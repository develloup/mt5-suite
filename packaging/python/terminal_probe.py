"""Noninteractive probe inside the exact installed MarketForge shell."""
import argparse
import json
import os
from pathlib import Path
import runpy
import shutil
import site
import sys


NATIVE_COMMANDS=('mt5sim-cpp','mt5sim-gui','mt5-inference-cli')
USER_PATHS={'MT5_ROOT':'','MT5_STORE':'MarketData','MT5_MODELS_ROOT':'Models',
            'MT5_ORCHESTRATIONS_ROOT':'Orchestrations','MT5_LOGS_ROOT':'Logs',
            'MT5_REPORTS_ROOT':'Reports','MT5_OUTPUT_ROOT':'Output','MT5_BENCHMARK_ROOT':'Benchmark'}


def require(condition,message):
    if not condition:raise ValueError(message)


def norm(path):
    # Do not dereference the Linux venv's Python symlink into the base interpreter.
    # On Windows, resolve short-name and junction aliases before comparison.
    return os.path.normcase(os.path.realpath(path) if os.name=='nt' else os.path.abspath(path))


def probe(root,developer=False):
    root=root.resolve()
    config=json.loads((root/'python/distribution.json').read_text(encoding='utf-8'))
    target=Path(sys.prefix)
    user=Path(os.environ['MARKETFORGE_HOME'])
    scripts=target/('Scripts' if os.name=='nt' else 'bin')
    suffix='.exe' if os.name=='nt' else ''
    require(sys.prefix!=sys.base_prefix and not site.ENABLE_USER_SITE,'Terminal Python is not isolated')
    require(norm(os.environ['VIRTUAL_ENV'])==norm(target),'Terminal VIRTUAL_ENV mismatch')
    require(Path.cwd().resolve()==user.resolve(),'Terminal working directory mismatch')
    require(set(key.upper() for key in os.environ if key.upper().startswith(('MT5_','MT5SIM_')))==set(USER_PATHS),
            'Terminal inherited development MT5 settings')
    for key,relative in USER_PATHS.items():
        require(Path(os.environ[key]).resolve()==(user/relative).resolve(),'Terminal path mismatch: '+key)
    require(not any(key.upper().startswith(('NODE_','NPM_','CONDA_','BASH_FUNC_')) for key in os.environ),
            'Terminal inherited foreign runtime settings')
    require(not any(key in os.environ for key in ('PYTHONPATH','PYTHONHOME','LD_LIBRARY_PATH','LD_PRELOAD',
                                                  'QT_PLUGIN_PATH','QT_QPA_PLATFORM_PLUGIN_PATH','QTDIR')),
            'Terminal inherited Python/Qt/native settings')
    parts=os.environ['PATH'].split(os.pathsep)
    if os.name=='nt':
        require(os.environ.get('NoDefaultCurrentDirectoryInExePath')=='1','Unsafe Windows terminal search order')
    require(len(parts)>=2 and all(os.path.isabs(part) for part in parts),'Terminal contains relative PATH entries')
    require(norm(parts[0])==norm(scripts),'Terminal did not prioritize the selected venv')
    require(norm(parts[1])==norm(root/'bin'),'Terminal did not prioritize the installed native commands')
    require(all(not Path(norm(part)).is_relative_to(Path(norm(root/'runtime'))) for part in parts),
            'Private runtime was exported on PATH')

    commands={}
    for name in ('python',*sorted(config['entry_points']),*NATIVE_COMMANDS):
        base=(root/'bin') if name in NATIVE_COMMANDS else scripts
        path=shutil.which(name+suffix)
        require(path is not None and norm(path)==norm(base/(name+suffix)),
                'Terminal command resolved outside selected installation: '+name)
        commands[name]=str(Path(path).absolute())

    result={'prefix':str(target),'virtual_env':os.environ['VIRTUAL_ENV'],'cwd':os.getcwd(),
            'root':str(user),'store':os.environ['MT5_STORE'],'models':os.environ['MT5_MODELS_ROOT'],
            'sdk':os.environ.get('MARKETFORGE_SDK_ROOT'),'isolated':True,
            'installation':str(root),'commands':commands,'path_entries':parts,'clean_environment':True,
            'private_runtime_not_on_path':True,'developer':developer}
    if config.get('dukascopy_node'):
        require(Path(os.environ['MARKETFORGE_INSTALL_ROOT']).resolve()==root,'Terminal installation root mismatch')
        marker=json.loads((target/'marketforge-environment.json').read_text(encoding='utf-8'))
        require(Path(marker['installation_root']).resolve()==root,'Terminal venv installation mismatch')
        from mt5_trading_common.market.ticks.dukascopy.runtime import command_prefix
        package='dukascopy-node@'+config['dukascopy_node']
        argv,private=command_prefix(package,'npx')
        runtime=root/'runtime/dukascopy'
        record=json.loads((runtime/'runtime.json').read_text(encoding='utf-8'))
        expected_node=root/'runtime/node'/('node.exe' if os.name=='nt' else 'node')
        expected_cli=(runtime/record['entry']).resolve()
        require(private and list(map(Path,argv))==[expected_node,expected_cli],
                'Terminal Common did not select the bundled Dukascopy CLI')
        result['dukascopy']={'package':package,'node':str(expected_node),'cli':str(expected_cli),'private':True}
    if developer:
        # Execute the shipped source without importing it as a module.
        # SourceFileLoader writes __pycache__ in a writable installation,
        # which violates the exact recorded payload inventory and leaves
        # files outside NSIS's uninstall inventory. run_path reads the .py
        # directly and does not create bytecode for this helper.
        namespace=runpy.run_path(str(root/'python/developer_probe.py'))
        measured=namespace['probe']()
        result.update(msvc_ready=measured['msvc_ready'],compiler_probe=measured['compiler_probe'])
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--developer',action='store_true')
    args=parser.parse_args()
    print(json.dumps(probe(Path(__file__).resolve().parents[1],args.developer)),flush=True)
