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
import zipfile

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('marketforge',ROOT/'tools/marketforge.py')
mf=importlib.util.module_from_spec(spec);spec.loader.exec_module(mf)
qt_spec=importlib.util.spec_from_file_location('marketforge_qt',ROOT/'tools/qt_runtime.py')
qt=importlib.util.module_from_spec(qt_spec);qt_spec.loader.exec_module(qt)


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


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
    archives=list(native.rglob(f'marketforge-{lock["version"]}-runtime-{platform}-x64-lightgbm.zip'))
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
    qt=destination/'bin/plugins/platforms'/('qwindows.dll' if platform=='windows' else 'libqxcb.so')
    if not qt.is_file():raise ValueError('Missing Qt platform plugin: '+str(qt))
    if platform=='windows':
        archives=list(native.rglob(f'marketforge-{lock["version"]}-mt5-windows-x64-lightgbm.zip'))
        if len(archives)!=1:raise ValueError('Missing matching MT5 inference ZIP')
        extract(archives[0],destination/'integrations/mt5')
        inference=destination/'bin/mt5_inference.dll'
        mt5=destination/'integrations/mt5/MQL5/Libraries/mt5_inference.dll'
        if sha(inference)!=sha(mt5):raise ValueError('Simulator and MT5 inference DLL differ')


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
            pars=configparser.ConfigParser(interpolation=None)
            scripts=names[0].removesuffix('METADATA')+'entry_points.txt'
            if scripts in zip.namelist():pars.read_string(zip.read(scripts).decode('utf-8'))
            for name in pars['console_scripts'] if pars.has_section('console_scripts') else []:
                if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]*',name) or name in entry_points or name.startswith('marketforge-'):
                    raise ValueError('Duplicate/reserved/invalid Python CLI: '+name)
                entry_points[name]=metadata['Name']
        extras={profile:sorted(set(expected.get('extras',{}).get(profile,[])+(expected.get('windows_extras',{}).get(profile,[]) if platform=='windows' else []))) for profile in ('base','full')}
        records.append({'file':wheel.name,'name':metadata['Name'],'sha256':sha(wheel),'component':component,'extras':extras})
        shutil.copy2(wheel,wheel_dir/wheel.name)
    if {x['component'] for x in records}!=set(mf.PYTHON_COMPONENTS) or len(records)!=len(mf.PYTHON_COMPONENTS):raise ValueError('Missing/duplicate own Python wheels')
    config={'version':lock['version'],'python_version':mf.versions(lock['version'])['python'],'lock_digest':mf.digest(lock),
            'supported_versions':lock['python']['supported_versions'],'runner':runner,'torch':lock['python']['torch'],
            'windows_python_id':'Python.Python.'+lock['build']['tool_python'],'wheels':records,'entry_points':entry_points,'dependency_locks':inventories}
    mf.write(destination/'python/distribution.json',config)
    shutil.copy2(ROOT/'packaging/python/setup.py',destination/'python/setup.py')
    if platform=='windows':shutil.copy2(ROOT/'packaging/windows/python.ps1',destination/'python/python.ps1')
    return config


def shell_text(text):return "'"+text.replace("'","'\\''")+"'"


def launchers(payload,config,platform):
    directory=payload/'bin';directory.mkdir(exist_ok=True)
    if platform=='linux':
        choices=' '.join('python'+v for v in reversed(config['supported_versions']))
        script='#!/bin/sh\nroot=/opt/marketforge\nfor py in '+choices+'; do\n  if command -v "$py" >/dev/null 2>&1; then\n    exec "$py" -X utf8 -I "$root/python/setup.py" --root "$root" "$@"\n  fi\ndone\necho "MarketForge: supported Python is missing" >&2\nexit 1\n'
        target=payload/'python/launch.sh';target.write_text(script);target.chmod(0o755)
        for name in config['entry_points']:
            path=directory/name;path.write_text('#!/bin/sh\nexec /opt/marketforge/python/launch.sh run '+shell_text(name)+' "$@"\n');path.chmod(0o755)
        for name,args in [('marketforge-python-setup','setup'),('marketforge-python-doctor','doctor')]:
            path=directory/name;path.write_text('#!/bin/sh\nexec /opt/marketforge/python/launch.sh '+args+' "$@"\n');path.chmod(0o755)
    else:
        state='%LOCALAPPDATA%\\MarketForge\\installations\\'+config['version']+'-'+config['lock_digest'][:16]+'\\python-env.txt'
        for name in config['entry_points']:
            (directory/(name+'.cmd')).write_text('@echo off\r\nsetlocal DisableDelayedExpansion\r\nif not exist "'+state+'" (\r\n  echo Run marketforge-python-setup first. 1>&2\r\n  exit /b 1\r\n)\r\nfor /f "tokens=2 delims=:" %%C in (\'chcp\') do set "MF_OLD_CP=%%C"\r\nchcp 65001 >nul\r\nfor /f "usebackq delims=" %%P in ("'+state+'") do set "MF_VENV=%%P"\r\nchcp %MF_OLD_CP% >nul\r\n"%MF_VENV%\\Scripts\\'+name+'.exe" %*\r\nexit /b %errorlevel%\r\n')
        (directory/'marketforge-python-setup.cmd').write_text('@echo off\r\npowershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0..\\python\\python.ps1" -Mode Setup %*\r\nexit /b %errorlevel%\r\n')
        (directory/'marketforge-shell.cmd').write_text('@echo off\r\nset "PATH=%~dp0;%PATH%"\r\ncmd.exe /K\r\n')


def build_deb(lock,payload,output,config):
    staging=output/'deb-root';root=staging/'opt/marketforge';root.parent.mkdir(parents=True);shutil.copytree(payload,root)
    wrappers=staging/'usr/bin';wrappers.mkdir(parents=True)
    for file in (payload/'bin').iterdir():
        if file.is_file() and file.suffix not in ('.so','.dll','.conf') and (file.stat().st_mode&0o111):
            target=wrappers/file.name;target.write_text('#!/bin/sh\nexec /opt/marketforge/bin/'+file.name+' "$@"\n');target.chmod(0o755)
    for relative,source in [('usr/share/applications/marketforge.desktop','marketforge.desktop'),('usr/share/icons/hicolor/scalable/apps/marketforge.svg','marketforge.svg')]:
        target=staging/relative;target.parent.mkdir(parents=True,exist_ok=True);shutil.copy2(ROOT/'packaging/linux'/source,target)
    control=staging/'DEBIAN';control.mkdir()
    version=lock['version'][1:].replace('-rc','~rc')
    highest=int(lock['python']['supported_versions'][-1].split('.')[1])+1
    depends=f'python3 (>= {lock["python"]["supported_versions"][0]}), python3 (<< 3.{highest}), python3-venv, libc6 (>= 2.39), libstdc++6, '+', '.join(qt.linux_runtime_packages())
    size=sum(p.stat().st_size for p in root.rglob('*') if p.is_file())//1024
    (control/'control').write_text(f'Package: marketforge-suite\nVersion: {version}\nArchitecture: amd64\nMaintainer: MarketForge contributors\nSection: science\nPriority: optional\nDepends: {depends}\nInstalled-Size: {size}\nHomepage: https://github.com/develloup/mt5-suite\nDescription: MarketForge trading research and simulation suite\n Includes simulator GUI/CLI, inference and own Python wheels.\n Run marketforge-python-setup as your normal user after installation.\n',encoding='utf-8')
    filename=output/'dist'/f'marketforge-suite_{version}_amd64.deb'
    subprocess.run(['dpkg-deb','--root-owner-group','--build',str(staging),str(filename)],check=True)
    subprocess.run(['dpkg-deb','--info',str(filename)],check=True)
    # Extract again, then inspect the installed path/permission contract.
    extracted=output/'deb-inspection';subprocess.run(['dpkg-deb','--extract',str(filename),str(extracted)],check=True)
    for name in ['mt5sim-gui','mt5sim-cpp','mt5-inference-cli','marketforge-python-setup',*config['entry_points']]:
        if not os.access(extracted/'usr/bin'/name,os.X_OK):raise ValueError('Missing executable DEB launcher: '+name)
    return filename


def nsis_string(value):return str(value).replace('$','$$').replace('"','$\\"')


def build_windows(lock,payload,output):
    compiler=shutil.which('makensis') or shutil.which('makensis.exe')
    if not compiler:
        for parent in [os.environ.get('ProgramFiles(x86)',''),os.environ.get('ProgramFiles','')]:
            path=Path(parent)/'NSIS/makensis.exe'
            if path.is_file():compiler=str(path);break
    if not compiler:raise ValueError('NSIS makensis is required (preinstalled on windows-2022)')
    if sys.platform=='win32':
        powershell=Path(os.environ['SystemRoot'])/'System32/WindowsPowerShell/v1.0/powershell.exe'
        check="$tokens=$null;$errors=$null;[void][System.Management.Automation.Language.Parser]::ParseFile($env:MF_PS_FILE,[ref]$tokens,[ref]$errors);if($errors.Count){$errors | ForEach-Object {Write-Error $_};exit 1}"
        subprocess.run([str(powershell),'-NoProfile','-NonInteractive','-Command',check],check=True,
                       env={**os.environ,'MF_PS_FILE':str(payload/'python/python.ps1')})
    build=output/'nsis';build.mkdir()
    shutil.copy2(ROOT/'packaging/windows/installer.nsi',build/'installer.nsi')
    filename=(output/'dist'/f'marketforge-{lock["version"]}-windows-x64-setup.exe').resolve()
    (build/'build.nsh').write_text('!define MF_VERSION "'+lock['version']+'"\n!define MF_WINDOWS_VERSION "'+mf.versions(lock['version'])['numeric']+'.0"\n!define MF_PAYLOAD "'+nsis_string(payload.resolve())+'"\n!define MF_OUTPUT "'+nsis_string(filename)+'"\n',encoding='utf-8')
    files=['Delete "$INSTDIR\\'+nsis_string(p.relative_to(payload).as_posix().replace('/','\\'))+'"' for p in sorted(payload.rglob('*')) if p.is_file()]
    folders=['RMDir "$INSTDIR\\'+nsis_string(p.relative_to(payload).as_posix().replace('/','\\'))+'"' for p in sorted(payload.rglob('*'),key=lambda p:len(p.parts),reverse=True) if p.is_dir()]
    (build/'uninstall-files.nsh').write_text('\n'.join(files+folders)+'\n',encoding='utf-8')
    subprocess.run([compiler,str((build/'installer.nsi').resolve())],cwd=build,check=True)
    if filename.read_bytes()[:2]!=b'MZ':raise ValueError('NSIS did not produce a Windows executable')
    return filename


def package(lock,native,python,output,platform):
    mf.validate(lock,locked=True)
    if output.exists():raise ValueError('Use a NEW packaging output directory')
    output.mkdir(parents=True);(output/'dist').mkdir();payload=output/'payload'
    native_payload(lock,native,payload,platform)
    config=python_payload(lock,python,payload,platform);launchers(payload,config,platform)
    mf.write(payload/'installation.json',{'product':lock['product'],'version':lock['version'],'platform':platform,'lock_digest':mf.digest(lock)})
    built=build_deb(lock,payload,output,config) if platform=='linux' else build_windows(lock,payload,output)
    report={'success':True,'version':lock['version'],'lock_digest':mf.digest(lock),'installer':built.name,'sha256':sha(built),'python_wheels':config['wheels']}
    mf.write(output/'summary.json',report);mf.write(output/'marketforge-versions.json',report)
    return built


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock',type=Path,default=ROOT/'.marketforge/lock.json')
    parser.add_argument('--native',type=Path,required=True);parser.add_argument('--python',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--platform',choices=('linux','windows'),required=True)
    args=parser.parse_args()
    try:print(package(mf.read(args.lock),args.native.resolve(),args.python.resolve(),args.output.resolve(),args.platform))
    except Exception as exc:
        if args.output.is_dir():mf.write(args.output/'failure.json',{'success':False,'error':str(exc)})
        raise
