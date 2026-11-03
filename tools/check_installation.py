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
import sys
import traceback

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'tools'))
import marketforge as mf
from cpp_integration_fixture import generate

REQUIRED=('fresh_install','native','python','reinstall','uninstall','data_preserved')


def installed_version(text,expected):
    if text.strip()!=expected:raise ValueError(f'Installed version mismatch: {text!r}, expected {expected}')


def nsis_command(executable,arguments,directory,uninstall=False):
    # NSIS parses the unquoted remainder after /D= or _?=, even with spaces.
    # subprocess's list quoting would put quotes around this special last token.
    command=subprocess.list2cmdline([str(executable)])
    for argument in map(str,arguments):
        if argument.startswith('/PYTHON='):
            command+=' /PYTHON='+subprocess.list2cmdline([argument[len('/PYTHON='):]])
        else:command+=' '+subprocess.list2cmdline([argument])
    return command+(' _?=' if uninstall else ' /D=')+str(directory)


def cmd_command(executable,launcher,option):
    # cmd /s /c needs an outer pair around a quoted executable with spaces.
    return f'{subprocess.list2cmdline([str(executable)])} /d /s /c ""{launcher}" {option}"'


def installer_file(folder,version,windows):
    name=(f'marketforge-{version}-windows-x64-setup.exe' if windows else
          f'marketforge-suite_{version[1:].replace("-rc","~rc")}_amd64.deb')
    paths=list(folder.rglob(name))
    if len(paths)!=1:raise ValueError('Missing/ambiguous installer: '+name)
    return paths[0].resolve()


def environment(output,windows):
    result={k:v for k,v in os.environ.items() if not k.startswith(('PYTHON','PIP_','QT_')) and k not in
            {'VIRTUAL_ENV','CONDA_PREFIX','LD_LIBRARY_PATH','LD_PRELOAD','QTDIR'}}
    result['PYTHONUTF8']='1';result['QT_QPA_PLATFORM']='offscreen'
    # Disposable test data, with a space and non-ASCII path for the venv launchers.
    result['LOCALAPPDATA' if windows else 'XDG_DATA_HOME']=str(output/'User data ü')
    return result


class Verification:
    def __init__(self,lock,installers,output):
        self.lock=lock;self.installers=installers;self.output=output;self.windows=sys.platform=='win32'
        self.env=environment(output,self.windows);self.checked={};self.pending={};self.venvs=[]
        self.user=output/'User data ü';self.user.mkdir(parents=True)
        self.sentinel=self.user/'models-and-results.txt';self.sentinel.write_text('preserve user data\n')
        mf.write(output/'verification.lock.json',lock)
        self.evidence={'version':lock['version'],'lock_digest':mf.digest(lock),'checks':self.checked,
                       'upgrade_from':lock.get('verification',{}).get('upgrade_from'),'profile':'base',
                       'python':sys.version,'platform':sys.platform}

    def command(self,args,timeout=600,env=None):
        with (self.output/'commands.log').open('a',encoding='utf-8') as stream:
            stream.write('\n$ '+(args if isinstance(args,str) else repr(list(map(str,args))))+'\n');stream.flush()
            result=subprocess.run(args if isinstance(args,str) else list(map(str,args)),cwd=self.output,
                env=env or self.env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,
                text=True,encoding='utf-8',errors='replace',timeout=timeout)
            stream.write(result.stdout);stream.write(f'\nExit: {result.returncode}\n')
        if result.returncode:raise RuntimeError(f'Command failed ({result.returncode}); see {self.output / "commands.log"}\n{result.stdout[-4000:]}')
        return result.stdout

    def root(self,version):
        return self.output/'Program Files'/'MarketForge'/version if self.windows else Path('/opt/marketforge')

    def install(self,file,version):
        root=self.root(version);self.pending[version]=root
        if self.windows:
            self.command(nsis_command(file,['/S','/PYTHON='+sys.executable],root),timeout=1200)
        else:
            self.command(['sudo','-n','apt-get','install','-y',file],timeout=600)
            # The DEB has no root postinst; set up Python as the normal user.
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
        menu=Path(os.environ['APPDATA'])/'Microsoft/Windows/Start Menu/Programs'/('MarketForge '+version)
        for name in ('Simulator','MarketForge Shell','Python einrichten','Deinstallieren'):
            if (menu/(name+'.lnk')).is_file()!=present:raise ValueError('Incorrect Start Menu state: '+name)

    def native(self,root):
        suffix='.exe' if self.windows else '';binary=root/'bin';library=root/('bin' if self.windows else 'lib')
        clean=self.env.copy()
        if self.windows:
            system=Path(os.environ['SystemRoot']);clean['PATH']=os.pathsep.join(map(str,[binary,system/'System32',system]))
        else:clean['PATH']='/usr/bin:/bin'
        self.command([sys.executable,'-X','utf8','-I',ROOT/'tools/verify_cpp_versions.py','--runtime',root,
                      '--lock',self.output/'verification.lock.json','--output',self.output/'installed-binaries.json'],env=clean)
        for name in ('mt5sim-cpp','mt5sim-gui','mt5-inference-cli'):
            installed_version(self.command([binary/(name+suffix),'--version'],env=clean),self.lock['version'])
        self.command([binary/('mt5sim-gui'+suffix),'--help'],env=clean)
        inference=library/('mt5_inference.dll' if self.windows else 'libmt5_inference.so')
        info=self.command([binary/('mt5-inference-cli'+suffix),'--library',inference,'--info'],env=clean)
        if 'lightgbm' not in info.lower():raise ValueError('Wrong inference backend')
        modules=sorted((binary/'eas').glob('*.dll' if self.windows else '*.so'))
        if not modules:raise ValueError('No packaged EAs')
        for module in modules:self.command([binary/('mt5sim-cpp'+suffix),'ea','check',module,'--library-path',library],env=clean)
        data=self.output/'replay-data';store=generate(data);report=self.output/'replay-report'
        self.command([binary/('mt5sim-cpp'+suffix),'run','--root-dir',data,'--market-data-dir',store,
            '--market-data-provider','dukascopy','--ea',binary/'eas'/('model_inference_ea.dll' if self.windows else 'model_inference_ea.so'),
            '--library-path',library,'--symbol','EURUSD','--timeframe','M5','--ea-config','ModelDirectory='+str(ROOT/'cpp/fixtures/lightgbm'),
            '--start','05.01.2026','--end','10.01.2026','--output-dir',report],env=clean)
        result=mf.read(report/'report.json')
        if result.get('status')!='completed' or result.get('metrics',{}).get('trades',0)<=0:raise ValueError('Installed simulation did not trade')
        self.evidence['replay']={'status':result['status'],'trades':result['metrics']['trades'],'ea_modules':len(modules)}
        self.checked['native']=True

    def python(self,root):
        config=mf.read(root/'python/distribution.json');key=config['version']+'-'+config['lock_digest'][:16]
        cache=self.user/('MarketForge' if self.windows else 'marketforge')
        pointer=cache/'installations'/key/'python-env.txt';target=Path(pointer.read_text(encoding='utf-8').strip())
        if not target.resolve().is_relative_to((cache/'venvs'/key).resolve()):raise ValueError('Venv outside per-user installation')
        marker=target/'marketforge-environment.json';identity=mf.read(marker)
        if identity!={'version':self.lock['version'],'lock_digest':mf.digest(self.lock),'python':self.lock['build']['tool_python'],'profile':'base'}:
            raise ValueError('Incorrect installed environment identity')
        executable=target/('Scripts/python.exe' if self.windows else 'bin/python')
        self.command([executable,'-X','utf8','-I','-m','pip','--isolated','check'])
        code='import importlib.metadata as m,json,site,sys; assert sys.prefix!=sys.base_prefix and not site.ENABLE_USER_SITE; assert all(m.version(n)==sys.argv[2] for n in json.loads(sys.argv[1]))'
        self.command([executable,'-X','utf8','-I','-c',code,json.dumps([r['name'] for r in config['wheels']]),config['python_version']])
        for name in config['entry_points']:
            launcher=root/'bin'/(name+('.cmd' if self.windows else ''))
            for option in ('--version','--help'):
                args=[str(launcher),option]
                if self.windows:args=cmd_command(os.environ['ComSpec'],launcher,option)
                text=self.command(args,timeout=120)
                if option=='--version':installed_version(text,self.lock['version'])
        self.checked['python']=True
        self.evidence['environment']={'path':str(target),'identity':identity,'entry_points':sorted(config['entry_points'])}
        snapshot=(marker,marker.read_bytes(),marker.stat().st_mtime_ns)
        self.venvs.append((target,snapshot));return snapshot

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
        if not self.windows and (Path('/usr/bin/mt5sim-cpp').exists() or Path('/usr/share/applications/marketforge.desktop').exists()):
            raise ValueError('DEB uninstall left launchers/desktop entry')
        self.pending.pop(version,None)

    def retained(self):
        if self.sentinel.read_text()!='preserve user data\n':raise ValueError('Uninstall changed user data')
        for target,(marker,data,_) in self.venvs:
            if not target.is_dir() or marker.read_bytes()!=data:raise ValueError('Uninstall changed user venv')
        self.checked['data_preserved']=True

    def execute(self):
        version=self.lock['version'];file=installer_file(self.installers,version,self.windows)
        # Start without an existing managed application or this verification's venv.
        if self.root(version).exists():raise ValueError('Verification needs a fresh application installation')
        root=self.install(file,version);self.checked['fresh_install']=True
        self.native(root);snapshot=self.python(root)
        self.install(file,version)
        marker,data,mtime=snapshot
        if marker.read_bytes()!=data or marker.stat().st_mtime_ns!=mtime:raise ValueError('Reinstall rebuilt an existing ready environment')
        installed_version(self.command([root/'bin'/('mt5sim-cpp.exe' if self.windows else 'mt5sim-cpp'),'--version']),version)
        self.checked['reinstall']=True
        self.uninstall(version);self.checked['uninstall']=True;self.retained()
        old=self.evidence['upgrade_from']
        if old:
            folder=self.output/'previous';folder.mkdir()
            pattern=f'marketforge-{old}-windows-x64-setup.exe' if self.windows else f'marketforge-suite_{old[1:]}_amd64.deb'
            self.command(['gh','release','download',old,'--repo',os.environ['GITHUB_REPOSITORY'],'--pattern',pattern,'--dir',folder])
            self.install(installer_file(folder,old,self.windows),old)
            root=self.install(file,version)
            installed_version(self.command([root/'bin'/('mt5sim-cpp.exe' if self.windows else 'mt5sim-cpp'),'--version']),version)
            self.python(root);self.checked['upgrade']=True
            self.uninstall(version)
            if self.windows:self.uninstall(old)
            else:self.pending.pop(old,None) # Debian replaced this older package.
            self.retained()
        else:self.checked['upgrade']='not_tested_no_previous_version'


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--lock',type=Path,default=ROOT/'.marketforge/lock.json')
    parser.add_argument('--installers',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--execute',action='store_true');args=parser.parse_args();lock=mf.validate(mf.read(args.lock),locked=True)
    if not args.execute:
        print(json.dumps({'version':lock['version'],'runner':lock['build']['windows_runner' if sys.platform=='win32' else 'linux_runner'],
                          'checks':REQUIRED,'upgrade_from':lock.get('verification',{}).get('upgrade_from'),'execute':False},indent=2));return
    if os.environ.get('GITHUB_ACTIONS')!='true' or os.environ.get('RUNNER_ENVIRONMENT')!='github-hosted':
        raise ValueError('--execute is restricted to disposable GitHub-hosted runners')
    if f'{sys.version_info.major}.{sys.version_info.minor}'!=lock['build']['tool_python']:
        raise ValueError('Use the manifest build.tool_python for installation verification')
    output=args.output.resolve()
    if output.exists():raise ValueError('Use a NEW verification output directory')
    output.mkdir(parents=True);verification=Verification(lock,args.installers.resolve(),output);success=False
    try:
        verification.execute();success=True
    except BaseException:
        verification.evidence['error']=traceback.format_exc();raise
    finally:
        cleanup=[]
        for version in list(verification.pending)[::-1]:
            try:verification.uninstall(version)
            except Exception:cleanup.append(traceback.format_exc())
        if cleanup:verification.evidence['cleanup_errors']=cleanup;success=False
        # Retain pip setup diagnostics from outside the application payload too.
        for index,file in enumerate(verification.user.rglob('*-setup.log')):shutil.copy2(file,output/f'python-setup-{index}.log')
        verification.evidence['success']=success
        mf.write(output/'installation.json',verification.evidence)
        report={'success':success,'version':lock['version'],'lock_digest':mf.digest(lock)}
        mf.write(output/'summary.json',report);mf.write(output/'marketforge-versions.json',report)
        # User data/venvs belong to the disposable runner, not the artifact upload.
        if verification.user.exists():shutil.rmtree(verification.user)
        if cleanup:raise RuntimeError('Installer cleanup failed; see installation.json')


if __name__=='__main__':main()
