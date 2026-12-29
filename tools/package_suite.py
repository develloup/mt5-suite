#!/usr/bin/env python3
"""Combine validated native/Python artifacts into a DEB or per-user Windows Setup."""
import argparse
import configparser
import email.parser
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import zipfile
from xml.etree import ElementTree

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('marketforge',ROOT/'tools/marketforge.py')
mf=importlib.util.module_from_spec(spec);spec.loader.exec_module(mf)
qt_spec=importlib.util.spec_from_file_location('marketforge_qt',ROOT/'tools/qt_runtime.py')
qt=importlib.util.module_from_spec(qt_spec);qt_spec.loader.exec_module(qt)
node_spec=importlib.util.spec_from_file_location('marketforge_node',ROOT/'tools/node_runtime.py')
node_runtime=importlib.util.module_from_spec(node_spec);node_spec.loader.exec_module(node_runtime)
duka_spec=importlib.util.spec_from_file_location('marketforge_dukascopy',ROOT/'tools/dukascopy_runtime.py')
dukascopy_runtime=importlib.util.module_from_spec(duka_spec);duka_spec.loader.exec_module(dukascopy_runtime)


DATA_MANAGER_SVG_MEMBER = 'mt5_trading_common/market_data_manager/gui/icons/mt5-data-manager.svg'
DATA_MANAGER_SVG = 'share/icons/marketforge-data-manager.svg'
DATA_MANAGER_ICO = 'share/icons/marketforge-data-manager.ico'
WINDOWS_ICON = ROOT/'packaging/windows/marketforge-data-manager.ico'


def sha(path):return mf.file_sha256(path)


def stage_data_manager_icon(payload, config, platform):
    """Use the exact Common wheel's SVG; never use the generic suite icon."""
    if 'mt5-data-manager' not in config['entry_points']:
        return
    records=[record for record in config['wheels'] if record['component']=='common_py']
    if (len(records)!=1 or records[0]['name']!=config['entry_points']['mt5-data-manager']):
        raise ValueError('Data Manager entry point must be provided by Common-Python')
    wheel=payload/'python/wheels'/records[0]['file']
    with zipfile.ZipFile(wheel) as archive:
        if archive.namelist().count(DATA_MANAGER_SVG_MEMBER)!=1:
            raise ValueError('Common-Python wheel must contain the unique Data Manager SVG (DM10)')
        svg=archive.read(DATA_MANAGER_SVG_MEMBER)
    if ElementTree.fromstring(svg).tag!='{http://www.w3.org/2000/svg}svg':
        raise ValueError('Invalid Data Manager SVG')
    if platform=='linux':
        target=payload/DATA_MANAGER_SVG
        target.parent.mkdir(parents=True,exist_ok=True)
        target.write_bytes(svg)
    elif platform=='windows':
        expected=WINDOWS_ICON.with_suffix('.svg.sha256').read_text(encoding='ascii').strip()
        # Git may use CRLF for a Windows checkout of the same XML source.
        normalized=svg.replace(b'\r\n',b'\n').replace(b'\r',b'\n')
        if hashlib.sha256(normalized).hexdigest()!=expected:
            raise ValueError('Data Manager SVG changed; regenerate Windows ICO with tools/generate_data_manager_ico.py')
        target=payload/DATA_MANAGER_ICO
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(WINDOWS_ICON,target)
    else:
        raise ValueError('Unknown Data Manager icon platform: '+platform)


def extract(archive,destination):
    with zipfile.ZipFile(archive) as zip:
        for member in zip.infolist():
            path=Path(member.filename)
            if path.is_absolute() or '..' in path.parts or '\\' in member.filename or ':' in member.filename or stat.S_ISLNK(member.external_attr>>16):
                raise ValueError('Unsafe ZIP entry: '+member.filename)
        zip.extractall(destination)
        for member in zip.infolist():
            target=destination/member.filename
            if target.is_file() and (member.external_attr>>16)&0o111:target.chmod(0o755)


def native_payload(lock,native,destination,platform):
    versions=list(native.rglob('marketforge-versions.json'));summaries=list(native.rglob('summary.json'))
    if len(versions)!=1 or len(summaries)!=1 or not mf.read(summaries[0]).get('success'):
        raise ValueError('Native build did not complete successfully')
    report=mf.read(versions[0])
    if report.get('version')!=lock['version'] or report.get('lock_digest')!=mf.digest(lock):
        raise ValueError('Native artifact belongs to another baseline')
    variant = mf.native_archive_specs(lock, platform)[0][1]
    archives=list(native.rglob(f'marketforge-{lock["version"]}-runtime-{platform}-x64-{variant}.zip'))
    if len(archives)!=1:raise ValueError('Expected exactly one matching native runtime ZIP')
    extract(archives[0],destination)
    if mf.read(destination/'suite.lock.json')!=lock:raise ValueError('Runtime ZIP has another source lock')
    checks=mf.read(destination/'SHA256SUMS.json')
    for path,expected in checks.items():
        relative=Path(path.replace('\\','/'))
        if relative.is_absolute() or '..' in relative.parts or sha(destination/relative)!=expected:
            raise ValueError('Native ZIP checksum mismatch: '+path)
    for name in ('mt5sim-cpp','mt5sim-gui','mt5-inference-cli'):
        if not (destination/'bin'/(name+('.exe' if platform=='windows' else ''))).is_file():raise ValueError('Missing native program: '+name)
    if 'indicator_cpp' in lock['components']:
        suffix = '.dll' if platform == 'windows' else '.so'
        indicators = sorted((destination/'bin/indicators').glob('*'+suffix))
        experts = sorted((destination/'bin/eas').glob('*'+suffix))
        chart = destination/'bin'/('mt5sim_chart_replay_host'+suffix)
        if not indicators or not experts or not chart.is_file():
            raise ValueError('Missing native program modules or chart replay host')
        binaries = {row['file'].replace('\\','/'): row for row in report.get('binaries', [])}
        for path, component in [(p, 'indicator_cpp') for p in indicators] + [(p, 'ea_cpp') for p in experts] + [(chart, 'simulator_cpp')]:
            row = binaries.get(path.relative_to(destination).as_posix(), {})
            if (row.get('component') != component or row.get('commit') != lock['components'][component]['commit']
                    or row.get('version') != lock['version'] or row.get('lock_digest') != mf.digest(lock)):
                raise ValueError('Missing/incorrect native module version evidence: '+str(path))
    if mf.managed_layout(lock):
        marker = destination / "marketforge-runtime.layout"
        if not marker.is_file() or marker.read_text(encoding="utf-8").strip() != mf.RUNTIME_MARKER:
            raise ValueError("Missing native managed runtime marker")
    if "inference_backends" in lock:
        provenance = mf.read(destination / "native-backend-provenance.json")
        mf.validate_native_provenance(lock, provenance, platform == "windows")
        if provenance != mf.read(summaries[0]).get("native_backend_provenance"):
            raise ValueError("Runtime SDK provenance differs from native build reports")
        mf.verify_backend_rows(lock, report, platform == "windows")
        for family, path in mf.inference_paths(destination, lock, platform == "windows").items():
            if not path.is_file():
                raise ValueError("Missing runtime inference: " + family)
        actual = {p.relative_to(destination).as_posix() for p in destination.rglob("*")
                  if p.is_file() and p.name != "SHA256SUMS.json"}
        if actual != {p.replace("\\", "/") for p in checks}:
            raise ValueError("Incomplete native runtime checksums")
    platform_plugin=destination/'bin/plugins/platforms'/('qwindows.dll' if platform=='windows' else 'libqxcb.so')
    if not platform_plugin.is_file():raise ValueError('Missing Qt platform plugin: '+str(platform_plugin))
    if platform=='windows' and mf.managed_layout(lock):
        qt.verify_windows_gui(destination)
    if platform=='windows' and 'inference_backends' not in lock:
        archives=list(native.rglob(f'marketforge-{lock["version"]}-mt5-windows-x64-lightgbm.zip'))
        if len(archives)!=1:raise ValueError('Missing matching MT5 inference ZIP')
        extract(archives[0],destination/'integrations/mt5')
        inference=destination/'bin/mt5_inference.dll'
        mt5=destination/'integrations/mt5/MQL5/Libraries/mt5_inference.dll'
        if sha(inference)!=sha(mt5):raise ValueError('Simulator and MT5 inference DLL differ')

    if platform == "windows" and "inference_backends" in lock:
        # MT5 integrations are separate release assets. Do not duplicate every
        # multi-hundred-MB backend in the simulator installer.
        import tempfile
        for family, path in mf.inference_paths(destination, lock, True).items():
            archives = list(native.rglob(f'marketforge-{lock["version"]}-mt5-windows-x64-{family}.zip'))
            if len(archives) != 1:
                raise ValueError("Missing matching MT5 inference ZIP: " + family)
            with tempfile.TemporaryDirectory() as d:
                folder = Path(d)
                extract(archives[0], folder)
                if mf.read(folder / "suite.lock.json") != lock:
                    raise ValueError("MT5 integration source lock mismatch")
                if mf.read(folder / "native-backend-provenance.json") != provenance[family]:
                    raise ValueError("MT5 integration provenance mismatch")
                checks = mf.read(folder / "SHA256SUMS.json")
                files = {p.relative_to(folder).as_posix() for p in folder.rglob("*")
                         if p.is_file() and p != folder / "SHA256SUMS.json"}
                if files != set(checks) or any(sha(folder / name) != checksum for name, checksum in checks.items()):
                    raise ValueError("MT5 integration checksum mismatch: " + family)
                libraries = folder / "MQL5/Libraries"
                expected = {p.name: sha(p) for p in path.parent.iterdir() if p.is_file()}
                actual = {p.name: sha(p) for p in libraries.iterdir() if p.is_file()}
                if actual != expected:
                    raise ValueError("Simulator/MT5 backend closure differs: " + family)


def relocate_example_modules(payload, examples, lock=None):
    for key, native_folder in (('experts', 'eas'), ('indicators', 'indicators')):
        folder = mf.workspace.name(lock, key)
        source = payload/'bin'/native_folder
        modules = sorted(source.glob('*.dll'))
        if not modules or not (examples/folder).is_dir():
            raise ValueError('Missing optional example modules or sources: '+folder)
        if set(source.iterdir()) != set(modules):
            raise ValueError('Unexpected files in native example directory: '+native_folder)
        for module in modules:
            target = examples/folder/module.name
            if target.exists():
                raise ValueError('Example module collision: '+str(target))
            shutil.move(module, target)
        source.rmdir()


def stage_sdk(lock, native, payload, platform):
    """Install the exact qualified SDK, never a separately resolved dependency."""
    variant = mf.native_archive_specs(lock, platform)[0][1]
    archives = list(native.rglob(f'marketforge-{lock["version"]}-sdk-{platform}-x64-{variant}.zip'))
    summaries = list(native.rglob('summary.json'))
    if len(archives) != 1 or len(summaries) != 1:
        raise ValueError('Missing unique developer SDK archive or build summary')
    mf.verify_sdk_evidence(lock, native, mf.read(summaries[0]), platform)
    target = payload/'sdk'
    if target.exists():
        raise ValueError('SDK destination already exists')
    extract(archives[0], target)
    identity = mf.read(target/'marketforge-sdk.json')
    if (mf.read(target/'suite.lock.json') != lock or
            identity.get('version') != lock['version'] or
            identity.get('lock_digest') != mf.digest(lock) or
            identity.get('platform') != platform or
            identity.get('configuration') != 'Release' or
            set(identity.get('families', [])) != set(mf.INFERENCE_FAMILIES)):
        raise ValueError('Developer SDK identity mismatch')
    if mf.component_tests.enabled(lock) and identity.get('workspace_paths') != {
            key: mf.workspace.name(lock, key) for key in ('experts', 'indicators', 'libraries')}:
        raise ValueError('Developer SDK workspace identity mismatch')
    checks = mf.read(target/'SHA256SUMS.json')
    actual = {p.relative_to(target).as_posix() for p in target.rglob('*')
              if p.is_file() and p != target/'SHA256SUMS.json'}
    if actual != set(checks) or any(sha(target/name) != value for name,value in checks.items()):
        raise ValueError('Developer SDK checksum mismatch')
    spec = importlib.util.spec_from_file_location('sdk_release', ROOT/'tools/sdk_release.py')
    sdk = importlib.util.module_from_spec(spec); spec.loader.exec_module(sdk)
    sdk.validate_layout(target, platform == 'windows')
    # The standalone archive retains its tutorials and registration scripts.
    # Installed examples are managed separately in the user data directories.
    shutil.rmtree(target/'examples')
    if platform == 'windows':
        sources = target/'example-sources'
        if not sources.is_dir():
            raise ValueError('Missing pinned example source trees')
        sources.rename(payload.parent/'example-data')
        relocate_example_modules(payload, payload.parent/'example-data', lock)
    for name in ('Register-Developer-Terminal.ps1', 'Developer-Terminal.cmd', 'install-sdk.sh'):
        (target/name).unlink(missing_ok=True)
    mf.write(target/'SHA256SUMS.json', {p.relative_to(target).as_posix():sha(p)
             for p in target.rglob('*') if p.is_file() and p != target/'SHA256SUMS.json'})


def python_payload(lock,artifacts,destination,platform):
    runner=lock['build']['windows_runner' if platform=='windows' else 'linux_runner']
    inventories={};selected=None
    for minor in lock['python']['supported_versions']:
        for profile in ('base','full'):
            name=f'marketforge-python-{runner}-{minor}-{profile}'
            folder=artifacts/name
            summaries=list(folder.rglob('summary.json'));versions=list(folder.rglob('marketforge-versions.json'));envs=list(folder.rglob('environment.json'))
            if len(summaries)!=1 or not mf.read(summaries[0]).get('success') or len(versions)!=1 or len(envs)!=1:
                raise ValueError('Missing successful Python cell: '+name)
            info=mf.read(versions[0])
            if info.get('version')!=lock['version'] or info.get('lock_digest')!=mf.digest(lock):raise ValueError('Mixed Python baselines: '+name)
            inventories[name]={x['metadata']['name']:x['metadata']['version'] for x in mf.read(envs[0])['installed']}
            if minor==lock['build']['tool_python'] and profile=='full':selected=folder
    records=[];entry_points={}
    wheel_dir=destination/'python/wheels';wheel_dir.mkdir(parents=True)
    for wheel in sorted(selected.rglob('*.whl')):
        if not wheel.name.endswith('-py3-none-any.whl'):raise ValueError('Installer needs universal own wheels; add an explicit platform adapter for '+wheel.name)
        with zipfile.ZipFile(wheel) as zip:
            names=[p for p in zip.namelist() if p.endswith('.dist-info/METADATA')]
            if len(names)!=1:raise ValueError('Invalid own wheel: '+wheel.name)
            metadata=email.parser.Parser().parsestr(zip.read(names[0]).decode('utf-8'))
            if metadata['Version']!=mf.versions(lock['version'])['python']:raise ValueError('Wrong own wheel version')
            infos=[p for p in zip.namelist() if p.startswith('marketforge_build/') and p.endswith('.json')]
            if len(infos)!=1:raise ValueError('Own wheel lacks unique build identity: '+wheel.name)
            info=json.loads(zip.read(infos[0]))
            component=info['component'];expected=lock['components'].get(component,{})
            if expected.get('kind')!='python' or info.get('commit')!=expected.get('commit') or info.get('lock_digest')!=mf.digest(lock):
                raise ValueError('Wrong own wheel source identity: '+wheel.name)
            if component=='common_py' and 'workspace_layout' in lock:
                member=mf.workspace.SOURCE.removeprefix('src/')
                if zip.namelist().count(member)!=1:
                    raise ValueError('Common wheel lacks unique workspace contract')
                mf.workspace.verify_source(lock,zip.read(member))
            pars=configparser.ConfigParser(interpolation=None)
            scripts=names[0].removesuffix('METADATA')+'entry_points.txt'
            if scripts in zip.namelist():pars.read_string(zip.read(scripts).decode('utf-8'))
            for name in pars['console_scripts'] if pars.has_section('console_scripts') else []:
                if (not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',name)
                        or name.casefold() in {key.casefold() for key in entry_points}
                        or name.casefold().startswith('marketforge-')
                        or name.casefold() in {'mt5sim-cpp','mt5sim-gui','mt5-inference-cli'}):
                    raise ValueError('Duplicate/reserved/invalid Python CLI: '+name)
                entry_points[name]=metadata['Name']
        extras={profile:mf.selected_profile(expected,profile,platform=='windows',component=lock['python'].get('profile_source')=='component') for profile in ('base','full')}
        records.append({'file':wheel.name,'name':metadata['Name'],'sha256':sha(wheel),'component':component,'extras':extras})
        shutil.copy2(wheel,wheel_dir/wheel.name)
    if {x['component'] for x in records}!=set(mf.PYTHON_COMPONENTS) or len(records)!=len(mf.PYTHON_COMPONENTS):raise ValueError('Missing/duplicate own Python wheels')
    config={'version':lock['version'],'python_version':mf.versions(lock['version'])['python'],'lock_digest':mf.digest(lock),
            'supported_versions':lock['python']['supported_versions'],'runner':runner,'torch':lock['python']['torch'],
            'windows_python_id':'Python.Python.'+lock['build']['tool_python'],
            **({'runtime_layout':lock['runtime_layout']} if mf.managed_layout(lock) else {}),
            **({'dukascopy_node':lock['build']['dukascopy_node']} if mf.managed_layout(lock) and 'dukascopy_node' in lock['build'] else {}),'wheels':records,'entry_points':entry_points,'dependency_locks':inventories}
    if 'workspace_layout' in lock:
        config['workspace_layout']=lock['workspace_layout']
    config['python_environment']=mf.workspace.python_environment_projection(lock)
    mf.write(destination/'python/distribution.json',config)
    for name in ('setup.py','workspace_layout.py'):
        shutil.copy2(ROOT/'packaging/python'/name,destination/'python'/name)
    if mf.managed_layout(lock):
        shutil.copy2(ROOT/'packaging/python/terminal_probe.py',destination/'python/terminal_probe.py')
    if platform=='windows':
        shutil.copy2(ROOT/'packaging/python/developer_probe.py',destination/'python/developer_probe.py')
    if platform=='windows':shutil.copy2(ROOT/'packaging/windows/python.ps1',destination/'python/python.ps1')
    return config


def shell_text(text):return "'"+text.replace("'","'\\''")+"'"


DATA_MANAGER_GUI_LAUNCHER = 'marketforge-data-manager-gui.exe'


def compile_data_manager_launcher(payload):
    """Build a windowed launcher using the Windows inbox .NET Framework compiler."""
    compiler=Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    if not compiler.is_file():raise ValueError('Windows .NET Framework C# compiler is missing: '+str(compiler))
    target=payload/'bin'/DATA_MANAGER_GUI_LAUNCHER
    subprocess.run([str(compiler),'/nologo','/target:winexe','/platform:x64','/optimize+',
                    '/reference:System.Web.Extensions.dll','/reference:System.Windows.Forms.dll',
                    '/out:'+str(target.resolve()),str(ROOT/'packaging/windows/data-manager-launcher.cs'),
                    str(ROOT/'packaging/windows/launcher-common.cs')],
                   cwd=compiler.parent,check=True,timeout=120)
    if not target.is_file():raise ValueError('Missing compiled Windows Data Manager GUI launcher')
    return target


def compile_cli_launchers(payload,config):
    """Compile one console PE, then install it under each own CLI name."""
    if not config['entry_points']:return
    compiler=Path(os.environ['SystemRoot'])/'Microsoft.NET/Framework64/v4.0.30319/csc.exe'
    if not compiler.is_file():raise ValueError('Windows .NET Framework C# compiler is missing: '+str(compiler))
    with tempfile.TemporaryDirectory(prefix='marketforge-cli-',dir=payload.parent) as tmp:
        target=Path(tmp)/'cli.exe'
        subprocess.run([str(compiler),'/nologo','/target:exe','/platform:x64','/optimize+',
                        '/reference:System.Web.Extensions.dll','/out:'+str(target.resolve()),
                        str(ROOT/'packaging/windows/cli-launcher.cs'),
                        str(ROOT/'packaging/windows/launcher-common.cs')],cwd=compiler.parent,check=True,timeout=120)
        if not target.is_file():raise ValueError('Missing compiled Windows CLI launcher')
        for name in config['entry_points']:
            executable=payload/'bin'/(name+'.exe')
            if executable.exists():raise ValueError('CLI launcher would overwrite installed native executable: '+name)
            shutil.copy2(target,executable)


def capture_codepage(variable):
    # Localized chcp output may end with a period (e.g. "Aktive Codepage: 850.").
    # Never feed leading whitespace or punctuation back into chcp.
    return ('set "'+variable+'="\r\n'
            'for /f "tokens=2 delims=:" %%C in (\'chcp\') do for /f "tokens=1 delims=. " %%D in ("%%C") do set "'+variable+'=%%D"\r\n')


def launchers(payload,config,platform):
    directory=payload/'bin';directory.mkdir(exist_ok=True)
    if platform=='linux':
        choices=' '.join('python'+v for v in reversed(config['supported_versions']))
        managed = mf.managed_layout(config)
        root_line = ('root=$(CDPATH= cd -- "$(dirname -- "$(readlink -f -- "$0")")/.." && pwd)\n'
                     if managed else 'root=/opt/marketforge\n')
        script='#!/bin/sh\n'+root_line+'for py in '+choices+'; do\n  if command -v "$py" >/dev/null 2>&1; then\n    exec "$py" -X utf8 -I "$root/python/setup.py" --root "$root" "$@"\n  fi\ndone\necho "MarketForge: supported Python is missing" >&2\nexit 1\n'
        target=payload/'python/launch.sh';target.write_text(script);target.chmod(0o755)
        launch = ('#!/bin/sh\n'+root_line+'exec "$root/python/launch.sh" '
                  if managed else '#!/bin/sh\nexec /opt/marketforge/python/launch.sh ')
        for name in config['entry_points']:
            path=directory/name;path.write_text(launch+'run '+shell_text(name)+' -- "$@"\n');path.chmod(0o755)
        commands=[('marketforge-python-setup','setup'),('marketforge-python-doctor','doctor')]
        if managed:commands.append(('marketforge-terminal','terminal'))
        for name,args in commands:
            path=directory/name;path.write_text(launch+args+' "$@"\n');path.chmod(0o755)
    else:
        managed = mf.managed_layout(config)
        for name in config['entry_points']:
            path=directory/(name+'.cmd')
            if managed:
                # Compatibility only; the EXE owns all selection and dispatch.
                path.write_text('@echo off\r\nsetlocal DisableDelayedExpansion\r\n"%~dp0'+name+'.exe" %*\r\nexit /b %errorlevel%\r\n',newline='')
            else:
                state='%LOCALAPPDATA%\\MarketForge\\installations\\'+config['version']+'-'+config['lock_digest'][:16]+'\\python-env.txt'
                path.write_text('@echo off\r\nsetlocal DisableDelayedExpansion\r\nif not exist "'+state+'" (\r\n  echo Run marketforge-python-setup first. 1>&2\r\n  exit /b 1\r\n)\r\n'+capture_codepage('MF_OLD_CP')+'if not defined MF_OLD_CP exit /b 1\r\nchcp 65001 >nul\r\nfor /f "usebackq delims=" %%P in ("'+state+'") do set "MF_VENV=%%P"\r\nchcp %MF_OLD_CP% >nul\r\n"%MF_VENV%\\Scripts\\'+name+'.exe" %*\r\nexit /b %errorlevel%\r\n',newline='')
        (directory/'marketforge-python-setup.cmd').write_text('@echo off\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\\python\\python.ps1" -Mode Setup -Root "%~dp0.." %*\r\nexit /b %errorlevel%\r\n')
        (directory/'marketforge-python-doctor.cmd').write_text(
            '@echo off\r\nsetlocal DisableDelayedExpansion\r\n'
            'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\\python\\python.ps1" -Mode Doctor -Root "%~dp0.." %*\r\n'
            'exit /b %errorlevel%\r\n')
        if managed:
            (directory/'marketforge-terminal.cmd').write_text(
                '@echo off\r\nsetlocal DisableDelayedExpansion\r\n'
                'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\\python\\python.ps1" -Mode Terminal -Root "%~dp0.." %*\r\n'
                'exit /b %errorlevel%\r\n')
            (directory/'marketforge-developer-terminal.cmd').write_text(
                '@echo off\r\nsetlocal DisableDelayedExpansion\r\n'
                'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\\python\\python.ps1" -Mode Terminal -Developer -Root "%~dp0.." %*\r\n'
                'exit /b %errorlevel%\r\n')
            shutil.copy2(ROOT/'packaging/windows/developer-init.cmd', directory/'marketforge-developer-init.cmd')
            (directory/'marketforge-shell.cmd').write_text(
                '@echo off\r\n"%~dp0marketforge-terminal.cmd" %*\r\n')
        else:
            (directory/'marketforge-developer-terminal.cmd').write_text(
                '@echo off\r\nsetlocal DisableDelayedExpansion\r\n'
                'powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\\python\\python.ps1" -Mode Terminal -Developer -Root "%~dp0.." %*\r\n'
                'exit /b %errorlevel%\r\n')
            shutil.copy2(ROOT/'packaging/windows/developer-init.cmd', directory/'marketforge-developer-init.cmd')
            (directory/'marketforge-shell.cmd').write_text('@echo off\r\nset "PATH=%~dp0;%PATH%"\r\ncmd.exe /K\r\n')


def build_deb(lock,payload,output,config):
    staging=output/'deb-root';root=staging/mf.linux_payload_root(lock).relative_to('/');root.parent.mkdir(parents=True);shutil.copytree(payload,root)
    wrappers=staging/'usr/bin';wrappers.mkdir(parents=True)
    for file in (payload/'bin').iterdir():
        if file.is_file() and file.suffix not in ('.so','.dll','.conf') and (file.stat().st_mode&0o111):
            target=wrappers/file.name
            if mf.managed_layout(lock):
                target.symlink_to(os.path.relpath(root/'bin'/file.name, wrappers))
            else:
                target.write_text('#!/bin/sh\nexec /opt/marketforge/bin/'+file.name+' "$@"\n');target.chmod(0o755)
    desktop_files=[('usr/share/applications/marketforge.desktop','marketforge.desktop'),('usr/share/icons/hicolor/scalable/apps/marketforge.svg','marketforge.svg')]
    if mf.managed_layout(lock):desktop_files.append(('usr/share/applications/marketforge-terminal.desktop','marketforge-terminal.desktop'))
    if 'mt5-data-manager' in config['entry_points']:
        desktop_files.append(('usr/share/applications/marketforge-data-manager.desktop','marketforge-data-manager.desktop'))
        target=staging/'usr/share/icons/hicolor/scalable/apps/marketforge-data-manager.svg'
        target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copy2(root/DATA_MANAGER_SVG,target)
    for relative,source in desktop_files:
        target=staging/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/'packaging/linux'/source,target)
    control=staging/'DEBIAN';control.mkdir()
    version=lock['version'][1:].replace('-rc','~rc')
    highest=int(lock['python']['supported_versions'][-1].split('.')[1])+1
    python_depends=f'python3 (>= {lock["python"]["supported_versions"][0]}), python3 (<< 3.{highest}), python3-venv'
    depends='libc6 (>= 2.39), libstdc++6, '+', '.join(qt.linux_runtime_packages())
    if mf.managed_layout(lock):
        depends+='\nRecommends: '+python_depends
    else:depends=python_depends+', '+depends
    size=sum(p.stat().st_size for p in root.rglob('*') if p.is_file())//1024
    (control/'control').write_text(f'Package: marketforge-suite\nVersion: {version}\nArchitecture: amd64\nMaintainer: MarketForge contributors\nSection: science\nPriority: optional\nDepends: {depends}\nInstalled-Size: {size}\nHomepage: https://github.com/develloup/mt5-suite\nDescription: MarketForge trading research and simulation suite\n Includes simulator GUI/CLI, inference and own Python wheels.\n Run marketforge-python-setup as your normal user after installation.\n',encoding='utf-8')
    filename=output/'dist'/f'marketforge-suite_{version}_amd64.deb'
    subprocess.run(['dpkg-deb','--root-owner-group','--build',str(staging),str(filename)],check=True)
    subprocess.run(['dpkg-deb','--info',str(filename)],check=True)
    # Extract again, then inspect the installed path/permission contract.
    extracted=output/'deb-inspection';subprocess.run(['dpkg-deb','--extract',str(filename),str(extracted)],check=True)
    names=['mt5sim-gui','mt5sim-cpp','mt5-inference-cli','marketforge-python-setup',*config['entry_points']]
    if mf.managed_layout(lock):names.append('marketforge-terminal')
    for name in names:
        if not os.access(extracted/'usr/bin'/name,os.X_OK):raise ValueError('Missing executable DEB launcher: '+name)
    if 'mt5-data-manager' in config['entry_points']:
        installed_icon=extracted/'usr/share/icons/hicolor/scalable/apps/marketforge-data-manager.svg'
        if not installed_icon.is_file() or sha(installed_icon)!=sha(payload/DATA_MANAGER_SVG):
            raise ValueError('Missing or incorrect DEB Data Manager icon')
    return filename


def nsis_string(value):return str(value).replace('$','$$').replace('"','$\\"')


def nsis_compiler():
    compiler=shutil.which('makensis') or shutil.which('makensis.exe')
    if not compiler:
        for parent in [os.environ.get('ProgramFiles(x86)',''),os.environ.get('ProgramFiles','')]:
            path=Path(parent)/'NSIS/makensis.exe'
            if path.is_file():compiler=str(path);break
    if not compiler:raise ValueError('NSIS makensis is required (preinstalled on windows-2022)')
    return compiler


def workspace_nsis(lock):
    # The validated portable contract contains no NSIS metacharacters.
    # Include is build-only: user installation needs no Common Python import.
    lines = [f'!define MF_WORKSPACE_{key.upper()} "{mf.workspace.name(lock, key)}"'
             for key in ('experts', 'indicators', 'inferences')]
    lines.append('!macro MF_InitializeWorkspace')
    for path in mf.workspace.provisioned_paths(lock, Path(), include_inference=False):
        relative = str(path).replace('/', '\\')
        lines.append('  CreateDirectory "$0\\' + relative + '"')
    lines.append('!macroend')
    return '\n'.join(lines) + '\n'


def build_windows(lock,payload,output):
    compiler=nsis_compiler()
    if sys.platform=='win32':
        powershell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        check="$tokens=$null;$errors=$null;[void][System.Management.Automation.Language.Parser]::ParseFile($env:MF_PS_FILE,[ref]$tokens,[ref]$errors);if($errors.Count){$errors | ForEach-Object {Write-Error $_};exit 1}"
        subprocess.run([str(powershell),'-NoProfile','-NonInteractive','-Command',check],check=True,
                       env={**os.environ,'MF_PS_FILE':str(payload/'python/python.ps1')})
    build=output/'nsis';build.mkdir()
    for name in ('installer.nsi','installer-preflight.nsh'):
        shutil.copy2(ROOT/'packaging/windows'/name,build/name)
    (build/'workspace.nsh').write_text(workspace_nsis(lock), encoding='utf-8')
    filename=(output/'dist'/f'marketforge-{lock["version"]}-windows-x64-setup.exe').resolve()
    (build/'build.nsh').write_text('!define MF_VERSION "'+lock['version']+'"\n!define MF_WINDOWS_VERSION "'+mf.versions(lock['version'])['numeric']+'.0"\n!define MF_PAYLOAD "'+nsis_string(payload.resolve())+'"\n!define MF_OUTPUT "'+nsis_string(filename)+'"\n',encoding='utf-8')
    if mf.managed_layout(lock):
        with (build/'build.nsh').open('a',encoding='utf-8') as stream:stream.write('!define MF_MANAGED_LAYOUT\n')
    if (payload/'bin/mt5-data-manager.cmd').is_file():
        if not (payload/'bin'/DATA_MANAGER_GUI_LAUNCHER).is_file():
            raise ValueError('Missing Windows Data Manager GUI launcher')
        if not (payload/DATA_MANAGER_ICO).is_file():
            raise ValueError('Missing Windows Data Manager icon')
        with (build/'build.nsh').open('a',encoding='utf-8') as stream:stream.write('!define MF_DATA_MANAGER\n')
    if (payload/'sdk/marketforge-sdk.json').is_file():
        with (build/'build.nsh').open('a',encoding='utf-8') as stream:stream.write('!define MF_SDK\n')
    example_data = payload.parent/'example-data'
    if example_data.is_dir():
        with (build/'build.nsh').open('a', encoding='utf-8') as stream:
            stream.write('!define MF_EXAMPLE_DATA \"'+nsis_string(example_data.resolve())+'\"\n')
    files=['Delete "$INSTDIR\\'+nsis_string(p.relative_to(payload).as_posix().replace('/','\\'))+'"' for p in sorted(payload.rglob('*')) if p.is_file()]
    folders=['RMDir "$INSTDIR\\'+nsis_string(p.relative_to(payload).as_posix().replace('/','\\'))+'"' for p in sorted(payload.rglob('*'),key=lambda p:len(p.parts),reverse=True) if p.is_dir()]
    (build/'uninstall-files.nsh').write_text('\n'.join(files+folders)+'\n',encoding='utf-8')
    subprocess.run([compiler,str((build/'installer.nsi').resolve())],cwd=build,check=True)
    with filename.open('rb') as stream:
        if stream.read(2)!=b'MZ':raise ValueError('NSIS did not produce a Windows executable')
    if filename.stat().st_size >= 2**31:
        raise ValueError('Windows installer exceeds the GitHub release asset limit (2 GiB)')
    return filename


def package(lock,native,python,output,platform,*,node_archive=None,dukascopy_lock=None):
    mf.validate(lock,locked=True)
    mf.workspace.layout(lock, required=True)
    node_settings=lock['build'].get('node_runtime') if mf.managed_layout(lock) else None
    dukascopy_version=lock['build'].get('dukascopy_node') if node_settings else None
    frozen=mf.dukascopy_record(lock,required=True)
    if dukascopy_lock is not None and dukascopy_version is None:
        raise ValueError('A Dukascopy lock requires an enabled private downloader')
    if dukascopy_lock is not None and dukascopy_runtime.make_record(dukascopy_runtime.verify_lock(dukascopy_lock,dukascopy_version),dukascopy_version)!=frozen:
        raise ValueError('External npm lock differs from frozen Suite lock')
    if node_archive is not None and node_settings is None:
        raise ValueError('A Node.js archive requires a managed Suite lock with build.node_runtime')
    if output.exists():raise ValueError('Use a NEW packaging output directory')
    output.mkdir(parents=True);(output/'dist').mkdir();payload=output/'payload'
    native_payload(lock,native,payload,platform)
    if "inference_backends" in lock:
        stage_sdk(lock,native,payload,platform)
    config=python_payload(lock,python,payload,platform);launchers(payload,config,platform)
    stage_data_manager_icon(payload,config,platform)
    if platform=='windows' and mf.managed_layout(lock):compile_cli_launchers(payload,config)
    if platform=='windows' and 'mt5-data-manager' in config['entry_points']:
        compile_data_manager_launcher(payload)
    node_record=duka_record=None
    if dukascopy_version:
        # Keep the verified upstream archive available for the build-only npm
        # implementation, without distributing npm or downloading Node twice.
        with tempfile.TemporaryDirectory(prefix='marketforge-node-') as tmp:
            spec=node_runtime.archive_spec(node_settings,platform)
            archive=Path(node_archive).resolve(strict=True) if node_archive else Path(tmp)/spec['archive']
            if node_archive is None:node_runtime.download(spec,archive)
            node_record=node_runtime.stage(node_settings,payload,platform,archive)
            duka_record=dukascopy_runtime.stage(dukascopy_version,payload,archive,spec,node_runtime,
                                                package_lock=frozen)
        for name in ('package-lock.json','licenses.json','SHA256SUMS.json'):
            shutil.copy2(payload/'runtime/dukascopy'/name,output/('dukascopy-'+name))
    elif node_settings:
        node_record=node_runtime.stage(node_settings,payload,platform,node_archive)
    mf.write(payload/'installation.json',{'product':lock['product'],'version':lock['version'],'platform':platform,'lock_digest':mf.digest(lock)})
    if platform == 'windows' and (output/'example-data').is_dir():
        (payload/'SHA256SUMS.json').unlink()
        mf.write(payload/'SHA256SUMS.json', mf.payload_inventory(payload))
    if mf.managed_layout(lock):
        mf.write(payload/'installed-payload.json',mf.payload_inventory(payload))
    built=build_deb(lock,payload,output,config) if platform=='linux' else build_windows(lock,payload,output)
    report={'success':True,'version':lock['version'],'lock_digest':mf.digest(lock),'installer':built.name,'sha256':sha(built),'python_wheels':config['wheels']}
    if mf.managed_layout(lock):report['payload_sha256']=sha(payload/'installed-payload.json')
    if node_record is not None:report['node_runtime']=node_record
    if duka_record is not None:report['dukascopy_runtime']=duka_record
    mf.write(output/'summary.json',report);mf.write(output/'marketforge-versions.json',report)
    return built


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock',type=Path,default=ROOT/'.marketforge/lock.json')
    parser.add_argument('--native',type=Path,required=True);parser.add_argument('--python',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--platform',choices=('linux','windows'),required=True)
    parser.add_argument('--node-archive',type=Path,help='Use a local official Node.js archive (locked SHA-256 still required)')
    parser.add_argument('--dukascopy-lock',type=Path,help='Assert an external npm v3 lock matches the frozen Suite lock')
    args=parser.parse_args()
    try:print(package(mf.read(args.lock),args.native.resolve(),args.python.resolve(),args.output.resolve(),args.platform,node_archive=args.node_archive,dukascopy_lock=args.dukascopy_lock))
    except Exception as exc:
        if args.output.is_dir():mf.write(args.output/'failure.json',{'success':False,'error':str(exc)})
        raise
