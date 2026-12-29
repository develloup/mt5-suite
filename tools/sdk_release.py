"""Assemble and verify the optional developer SDK independently of producer trees."""
import os
from pathlib import Path
import shutil

ROOT=Path(__file__).resolve().parents[1]
FAMILIES=('lightgbm','xgboost','catboost','pytorch')


def copy_tree(source,target):
    if not source.is_dir():raise ValueError('Missing SDK directory: '+str(source))
    shutil.copytree(source,target,dirs_exist_ok=True)


def stage(prefix,dependencies,runtime,variants,destination,lock,compiler,mf,run,windows):
    if destination.exists():raise ValueError('Use a new SDK destination')
    destination.mkdir()
    copy_tree(prefix/'include',destination/'include')
    copy_tree(prefix/'lib',destination/'lib')
    # No producer executables, Qt SDK or native backend development archives.
    (destination/'bin').mkdir()
    common=runtime/('bin' if windows else 'lib')
    for file in common.glob('*mt5_trading_common*'):
        if file.is_file():
            shutil.copy2(file,destination/('bin' if windows else 'lib')/file.name)
    shutil.copytree(dependencies,destination/'dependencies',ignore=shutil.ignore_patterns('debug'))
    for family in FAMILIES:
        variant=variants[family];target=destination/'inference'/family
        copy_tree(variant/'include',target/'include')
        copy_tree(variant/'lib',target/'lib')
        closure=mf.workspace.inference(lock,runtime,family)
        copy_tree(closure,target/('bin' if windows else 'lib'))
    copy_tree(variants['lightgbm']/'include',destination/'include')
    copy_tree(runtime/'licenses',destination/'licenses')
    copy_tree(ROOT/'packaging/sdk/examples',destination/'examples')
    (destination/'cmake').mkdir()
    shutil.copy2(ROOT/'packaging/sdk/MarketForgeSDK.cmake',destination/'cmake')
    for file in ('Developer-Terminal.cmd','Register-Developer-Terminal.ps1') if windows else ('install-sdk.sh',):
        if file == 'Developer-Terminal.cmd':
            text=(ROOT/'packaging/sdk'/file).read_text(encoding='utf-8')
            env=mf.workspace.environment(lock,Path())
            lines=[]
            for variable,relative in env.items():
                suffix='' if relative=='.' else '\\'+relative.replace('/', '\\')
                lines.append(f'set "{variable}=%MARKETFORGE_HOME%{suffix}"')
            (destination/file).write_text(text.replace('rem @WORKSPACE_ENVIRONMENT@', '\n'.join(lines)),encoding='utf-8')
        else:
            shutil.copy2(ROOT/'packaging/sdk'/file,destination/file)
    shutil.copy2(ROOT/'maintenance/sdk.md',destination/'README.md')
    (destination/'VERSION').write_text(lock['version']+'\n',encoding='utf-8')
    mf.write(destination/'marketforge-sdk.json',{'version':lock['version'],'lock_digest':mf.digest(lock),
        'platform':'windows' if windows else 'linux','compiler_id':compiler['compiler_id'],
        'compiler_version':compiler['compiler_version'],'families':list(FAMILIES),'configuration':'Release',
        'workspace_paths':{key:mf.workspace.name(lock,key) for key in ('experts','indicators','libraries')}})
    if not windows:
        # The imported libraries must resolve after moving SDK directories.
        # All variant closures were already patched by stage_inference.
        for folder in (destination/'lib',destination/'dependencies/lib'):
            for path in folder.glob('*.so*'):
                if not path.is_file():continue
                with path.open('rb') as stream:
                    if stream.read(4)!=b'\x7fELF':continue
                relative=os.path.relpath(destination/'dependencies/lib',folder)
                run(['patchelf','--set-rpath','$ORIGIN:$ORIGIN/'+relative,path])
    validate_layout(destination,windows)


def validate_layout(root,windows):
    def require(path):
        if not (root/path).is_file():raise ValueError('Missing developer SDK file: '+str(path))
    require('bin/mt5_trading_common.dll' if windows else 'lib/libmt5_trading_common.so')
    if windows:require('lib/mt5_trading_common.lib')
    for path in ('include/mt5sim/program_api.h','include/mt5trading/common/project_paths.hpp',
                 'lib/cmake/MT5Sim/MT5SimConfig.cmake','lib/cmake/MT5TradingCommon/MT5TradingCommonConfig.cmake',
                 'cmake/MarketForgeSDK.cmake','examples/CMakePresets.json','marketforge-sdk.json',
                 'lib/'+('mt5sim_sdk_network.lib' if windows else 'libmt5sim_sdk_network.a')):
        require(path)
    for family in FAMILIES:
        base=Path('inference')/family
        for path in ('include/mt5/inference/runtime_api.h','lib/cmake/mt5-inference/mt5-inference-config.cmake',
                     'bin/mt5_inference.dll' if windows else 'lib/libmt5_inference.so'):
            require(base/path)
        if windows:require(base/'lib/mt5_inference.lib')


def symbols(runtime,sdk,build,windows,run,*,lock,mf):
    """Retain own release symbols (not third-party or debug-runtime builds)."""
    target=sdk/'symbols';target.mkdir()
    if windows:
        expected={'common':[p.stem for p in (runtime/'bin').glob('*mt5_trading_common*.dll')],
                  'simulator':['mt5sim-cpp','mt5sim-gui','mt5sim_chart_replay_host'],
                  'ea':[p.stem for p in (runtime/'bin/eas').glob('*.dll')],
                  'indicator':[p.stem for p in (runtime/'bin/indicators').glob('*.dll')]}
        for family in FAMILIES:
            expected['inference-'+family]=['mt5_inference','mt5-inference-cli']
        for directory,names in expected.items():
            source=build/directory/'marketforge-symbols'
            if not names:raise ValueError('Missing own native modules: '+directory)
            (target/directory).mkdir()
            for name in names:
                pdb=source/(name+'.pdb')
                if not pdb.is_file():raise ValueError('Missing own native PDB: '+str(pdb))
                shutil.copy2(pdb,target/directory/pdb.name)
    else:
        files=[runtime/'bin'/x for x in ('mt5sim-cpp','mt5sim-gui','mt5sim_chart_replay_host.so','mt5-inference-cli')]
        files+=list((runtime/'bin/eas').glob('*.so'))+list((runtime/'bin/indicators').glob('*.so'))
        files+=list((runtime/'lib').glob('*mt5_trading_common*.so*'))
        files += [mf.workspace.inference(lock,runtime,x)/'libmt5_inference.so' for x in FAMILIES]
        for file in files:
            dst=target/(file.relative_to(runtime).as_posix()+'.debug')
            dst.parent.mkdir(parents=True,exist_ok=True)
            run(['objcopy','--only-keep-debug',file,dst])
            if not dst.is_file() or not dst.stat().st_size:raise ValueError('Missing debug symbols: '+str(file))


def verify(root,work,runtime,fixture_root,fixture_store,run,clean,windows,mf,compiler_pair=None):
    """Consume only the relocated SDK, not vcpkg or the producer build prefix."""
    source=work/'Examples source';work.mkdir()
    copy_tree(root/'examples',source)
    base={k:v for k,v in os.environ.items() if not k.startswith(('VCPKG','CMAKE_PREFIX','CMAKE_TOOLCHAIN','QT_','MT5_SDK')) and
          k not in ('LD_LIBRARY_PATH','LD_PRELOAD','CPATH','CPLUS_INCLUDE_PATH','LIBRARY_PATH','PKG_CONFIG_PATH','PKG_CONFIG_LIBDIR')}
    base['MARKETFORGE_SDK_ROOT']=str(root)
    base['PKG_CONFIG_PATH']=os.pathsep.join(map(str,[root/'dependencies/lib/pkgconfig',root/'dependencies/share/pkgconfig']))
    # Windows compiler environment comes from the established MSVC dev prompt,
    # not from a vcpkg build's PATH. SDK provenance is checked in CMake.
    preset='windows-msvc-release' if windows else 'linux-gcc-release'
    evidence={}
    for family in FAMILIES:
        build=work/('build-'+family)
        env=base.copy()
        env['PATH']=os.pathsep.join(map(str,[root/'bin',root/'dependencies/bin',root/'inference'/family/'bin',base.get('PATH','')]))
        if compiler_pair and not windows:
            env.update(CC=compiler_pair[0], CXX=compiler_pair[1])
        run(['cmake','--preset',preset,'-B',build,'-DMARKETFORGE_INFERENCE_BACKEND='+family],cwd=source,env=env)
        run(['cmake','--build',build,'--config','Release','--parallel','2'],cwd=source,env=env)
        run(['ctest','--test-dir',build,'-C','Release','--output-on-failure','--no-tests=error'],cwd=source,env=env)
        folder=build/'Release' if windows else build
        suffix='.dll' if windows else '.so'
        ea=folder/('example_inference_ea'+suffix)
        # Host resolution must use the installed runtime backend, not the SDK
        # library on PATH. The example's OnInit validates its ABI.
        host=runtime/'bin'/('mt5sim-cpp.exe' if windows else 'mt5sim-cpp')
        selected={**clean,'MARKETFORGE_INFERENCE_BACKEND':family}
        run([host,'ea','check',folder/('example_ea'+suffix)],cwd=work,env=selected)
        run([host,'ea','check',ea],cwd=work,env=selected)
        report=work/('host-'+family)
        run([host,'run','--root-dir',fixture_root,'--market-data-dir',fixture_store,
             '--market-data-provider','dukascopy','--ea',ea,'--symbol','EURUSD','--timeframe','M5',
             '--start','05.01.2026','--end','06.01.2026','--output-dir',report],cwd=work,env=selected)
        result=mf.read(report/'report.json')
        if result.get('status')!='completed':raise ValueError('SDK inference EA did not complete: '+family)
        evidence[family]={'examples':True,'host_replay':True}
    return evidence
