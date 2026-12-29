import configparser
import importlib.util
import json
import ntpath
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
pack=load('package_suite',ROOT/'tools/package_suite.py')
bootstrap=load('bootstrap',ROOT/'packaging/python/setup.py')
# Load repository-local helpers explicitly: the isolated CI invocation does
# not include tools/ in sys.path. Do this before any platform-specific skip.
shortcut_reader=load('windows_shortcut',ROOT/'tools/windows_shortcut.py')
mf=pack.mf


class InstallerTests(unittest.TestCase):
    def fixture(self,root,platform='linux'):
        manifest=mf.read(ROOT/'suite.json');manifest['version']='v1.0.0-rc1'
        manifest['components'].pop('indicator_cpp',None);manifest.pop('promotion',None);manifest.pop('python_dependencies',None);manifest['verification']={'upgrade_from':None};manifest.pop('inference_backends',None);manifest.pop('runtime_layout',None);manifest["build"].pop("dukascopy_qualification_source", None);manifest["build"].pop("external_runtime_source", None);manifest['build'].pop('workspace_source',None)
        for entry in manifest['components'].values():entry.pop('commit',None);entry['ref']='main'
        lock=mf.freeze(manifest,'a'*40,lambda repo,ref:'b'*40)
        native=root/'native';python=root/'python';payload=root/'native-tree';(payload/'bin').mkdir(parents=True)
        (payload/'bin/plugins/platforms').mkdir(parents=True)
        for name in ('mt5sim-cpp','mt5sim-gui','mt5-inference-cli'):
            path=payload/'bin'/(name+('.exe' if platform=='windows' else ''));path.write_bytes(b'MZfixture' if platform=='windows' else b'#!/bin/sh\nexit 0\n');path.chmod(0o755)
        (payload/'bin/plugins/platforms'/('qwindows.dll' if platform=='windows' else 'libqxcb.so')).write_bytes(b'plugin fixture')
        if platform=='windows':(payload/'bin/mt5_inference.dll').write_bytes(b'same inference')
        mf.write(payload/'suite.lock.json',lock)
        mf.write(payload/'SHA256SUMS.json',{p.relative_to(payload).as_posix():pack.sha(p) for p in payload.rglob('*') if p.is_file()})
        native.mkdir();runtime=native/f'marketforge-{lock["version"]}-runtime-{platform}-x64-lightgbm.zip'
        with zipfile.ZipFile(runtime,'w') as z:
            for p in payload.rglob('*'):
                if p.is_file():z.write(p,p.relative_to(payload))
        report={'version':lock['version'],'lock_digest':mf.digest(lock),'success':True}
        mf.write(native/'summary.json',report);mf.write(native/'marketforge-versions.json',report)
        if platform=='windows':
            with zipfile.ZipFile(native/f'marketforge-{lock["version"]}-mt5-windows-x64-lightgbm.zip','w') as z:z.writestr('MQL5/Libraries/mt5_inference.dll',b'same inference')
        runner=lock['build']['windows_runner' if platform=='windows' else 'linux_runner'];inventory=[]
        for key in mf.PYTHON_COMPONENTS:inventory.append({'metadata':{'name':'mt5-test-'+key.replace('_','-'),'version':'1.0.0rc1'}})
        for minor in lock['python']['supported_versions']:
            for profile in ('base','full'):
                folder=python/f'marketforge-python-{runner}-{minor}-{profile}'
                mf.write(folder/'summary.json',report);mf.write(folder/'marketforge-versions.json',report);mf.write(folder/'environment.json',{'installed':inventory})
                if minor!=lock['build']['tool_python'] or profile!='full':continue
                for key in mf.PYTHON_COMPONENTS:
                    module='mt5_test_'+key;name='mt5-test-'+key.replace('_','-');dist=module+'-1.0.0rc1.dist-info'
                    info={'version':lock['version'],'component':key,'commit':'b'*40,'lock_digest':mf.digest(lock)}
                    content={module+'.py':'import sys\ndef main():\n print("v1.0.0-rc1" if sys.argv[1:]==["--version"] else "help")\n return 0\n',
                             dist+'/METADATA':'Metadata-Version: 2.3\nName: '+name+'\nVersion: 1.0.0rc1\nRequires-Python: >=3.12\n',
                             dist+'/WHEEL':'Wheel-Version: 1.0\nGenerator: MarketForge test\nRoot-Is-Purelib: true\nTag: py3-none-any\n',
                             dist+'/entry_points.txt':'[console_scripts]\nmt5-test-'+key.replace('_','-')+' = '+module+':main\n',
                             'marketforge_build/'+key+'.json':json.dumps(info)}
                    content[dist+'/RECORD']=''.join(n+',,\n' for n in [*content,dist+'/RECORD'])
                    wheels=folder/'dist';wheels.mkdir(exist_ok=True)
                    with zipfile.ZipFile(wheels/(module+'-1.0.0rc1-py3-none-any.whl'),'w') as z:
                        for path,value in content.items():z.writestr(path,value)
        lock['python'].pop('profile_source', None)
        # Fixture wheels deliberately contain no optional third-party packages.
        for entry in lock['components'].values():
            if entry['kind']=='python':entry['extras']={'base':[],'full':[]};entry['windows_extras']={}
        # Updating fixture-only extras changes the lock digest; rewrite identity.
        report['lock_digest']=mf.digest(lock)
        mf.write(payload/'suite.lock.json',lock)
        mf.write(payload/'SHA256SUMS.json',{p.relative_to(payload).as_posix():pack.sha(p) for p in payload.rglob('*') if p.is_file() and p.name!='SHA256SUMS.json'})
        with zipfile.ZipFile(runtime,'w') as z:
            for p in payload.rglob('*'):
                if p.is_file():z.write(p,p.relative_to(payload))
        for file in [native/'summary.json',native/'marketforge-versions.json',*python.rglob('summary.json'),*python.rglob('marketforge-versions.json')]:mf.write(file,report)
        for wheel in python.rglob('*.whl'):
            with zipfile.ZipFile(wheel) as z:content={n:z.read(n) for n in z.namelist()}
            for path in content:
                if path.startswith('marketforge_build/'):info=json.loads(content[path]);info['lock_digest']=mf.digest(lock);content[path]=json.dumps(info).encode()
            with zipfile.ZipFile(wheel,'w') as z:
                for path,value in content.items():z.writestr(path,value)
        return lock,native,python

    @unittest.skipUnless(sys.platform=='linux' and shutil.which('dpkg-deb'),'Linux DEB tooling required')
    def test_real_deb_contains_gui_wheels_and_venv_launchers(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);lock,native,python=self.fixture(root)
            filename=pack.package(lock,native,python,root/'package','linux')
            version=subprocess.check_output(['dpkg-deb','--field',str(filename),'Version'],text=True).strip()
            self.assertEqual(version,'1.0.0~rc1')
            dependencies=subprocess.check_output(['dpkg-deb','--field',str(filename),'Depends'],text=True)
            for name in pack.qt.linux_runtime_packages():self.assertIn(name,dependencies)
            installed=root/'package/deb-inspection'
            self.assertTrue((installed/'usr/share/applications/marketforge.desktop').is_file())
            self.assertFalse((root/'package/deb-root/DEBIAN/postinst').exists())
            self.assertEqual(len(list((installed/'opt/marketforge/python/wheels').glob('*.whl'))),5)
            self.assertTrue(mf.read(root/'package/summary.json')['success'])

    def test_shortcut_reader_available_without_shell(self):
        # Exercise the same loaded verifier on every platform, including Linux.
        with tempfile.TemporaryDirectory() as d:
            link=Path(d)/'invalid.lnk';link.write_bytes(b'broken')
            with self.assertRaisesRegex(ValueError,'Cannot read Windows shortcut.*invalid.lnk'):
                shortcut_reader.verify_shortcut(link,Path(d)/'target.exe')

    @unittest.skipUnless(sys.platform=='win32', 'Real NSIS execution requires Windows')
    def test_nsis_created_shortcuts_are_read_without_shell(self):
        # Exercise NSIS's actual Shell Link serialization, not only synthetic
        # byte structures. No shell is invoked by the verification helper.
        compiler=pack.nsis_compiler()
        with tempfile.TemporaryDirectory(prefix='MarketForge shortcut probe ü ') as d:
            root=Path(d)
            binary=root/'installed/bin';binary.mkdir(parents=True)
            for name in ('mt5sim-gui.exe','marketforge-data-manager-gui.exe'):
                shutil.copy2(sys.executable,binary/name)
            (binary/'marketforge-terminal.cmd').write_text('@echo off\nexit /b 0\n',encoding='ascii')
            icon=root/'installed/share/icons/marketforge-data-manager.ico'
            icon.parent.mkdir(parents=True)
            shutil.copy2(ROOT/'packaging/windows/marketforge-data-manager.ico',icon)
            script=root/'nsis-shortcut-probe.nsi'
            shutil.copy2(ROOT/'tests/fixtures/nsis-shortcut-probe.nsi',script)
            result=subprocess.run([compiler,str(script)],cwd=root,capture_output=True,
                                  text=True,encoding='utf-8',errors='replace',timeout=120)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            result=subprocess.run([str(root/'nsis-shortcut-probe.exe'),'/S'],cwd=root,timeout=60)
            self.assertEqual(result.returncode,0)
            shortcut_reader.verify_shortcut(root/'Simulator.lnk',binary/'mt5sim-gui.exe',working_directory=binary)
            shortcut_reader.verify_shortcut(root/'Terminal.lnk',binary/'marketforge-terminal.cmd')
            shortcut_reader.verify_shortcut(root/'Data Manager.lnk',binary/'marketforge-data-manager-gui.exe',icon=icon)

    @unittest.skipUnless(sys.platform=='win32', 'Real NSIS execution requires Windows')
    def test_nsis_path_validation_executes_before_release_builds(self):
        # Compile and execute the same functions used by the delivered installer.
        # No Python setup, native build, registry entry, shortcut or data directory.
        # Windows preflight must fail if makensis is missing, not skip this test.
        compiler=pack.nsis_compiler()
        with tempfile.TemporaryDirectory(prefix='MarketForge path probe ') as d:
            root=Path(d)
            shutil.copy2(ROOT/'packaging/windows/installer-preflight.nsh',root)
            script=root/'nsis-root-probe.nsi'
            shutil.copy2(ROOT/'tests/fixtures/nsis-root-probe.nsi',script)
            result=subprocess.run([compiler,str(script)],cwd=root,capture_output=True,
                                  text=True,encoding='utf-8',errors='replace',timeout=120)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            executable=root/'nsis-root-probe.exe'
            base=root/'Neue Wurzel ü'
            program=base/'Programme'/'MarketForge'/'v1.1.0'
            data=base/'Benutzerdaten ü'/'MarketForge'
            cases=(
                ('fresh',str(program),str(data),True),
                ('sibling-prefix',str(program),str(program)+'-data',True),
                ('different-subtrees',str(program),str(data)+"\\",True),
                ('normalized-sibling',str(program),str(program/'..'/'other'),True),
                ('same',str(program),str(program),False),
                ('same-case-insensitive',str(program),str(program).upper(),False),
                ('same-trailing-separator',str(program),str(program)+"\\",False),
                ('data-inside-program',str(program),str(program/'data'/'new'),False),
                ('program-inside-data',str(program),str(program.parent),False),
                ('dotdot-overlap',str(program),str(data/'..'/'..'/'Programme'/'MarketForge'/'v1.1.0'),False),
                ('empty-data',str(program),'',False),
            )
            for label,program_path,data_path,accepted in cases:
                with self.subTest(case=label):
                    diagnostic=root/(label+'.log')
                    env={**os.environ,'MF_TEST_PROGRAM_ROOT':program_path,
                         'MF_TEST_DATA_ROOT':data_path,'MF_TEST_DIAGNOSTIC':str(diagnostic)}
                    # No path may be created just to normalize or validate it.
                    result=subprocess.run([str(executable),'/S'],cwd=root,env=env,timeout=60)
                    self.assertTrue(diagnostic.is_file(),'NSIS failed to write diagnostics')
                    lines=diagnostic.read_text(encoding='utf-16-le').splitlines()
                    self.assertEqual(lines[0],f'preflight: program={program_path} data={data_path}')
                    self.assertEqual(len(lines),3 if label=='empty-data' else 2,lines)
                    self.assertEqual(result.returncode,0 if accepted else 1,lines)
                    if accepted:
                        self.assertTrue(lines[-1].startswith('validated: program='),lines)
                        actual_program,actual_data=lines[-1].removeprefix('validated: program=').split(' data=',1)
                        self.assertEqual(ntpath.normpath(actual_program),ntpath.normpath(program_path))
                        self.assertEqual(ntpath.normpath(actual_data),ntpath.normpath(data_path))
                    else:
                        self.assertEqual(lines[-1],f'invalid data root: program={program_path} data={data_path}')
                    self.assertFalse(base.exists(),'Preflight created a program/data directory')

    @unittest.skipUnless(sys.platform=='win32', 'Real NSIS execution requires Windows')
    def test_nsis_registry_enumeration_terminates(self):
        import uuid
        import winreg
        compiler=pack.nsis_compiler()
        with tempfile.TemporaryDirectory(prefix='MarketForge registry probe ') as d:
            root=Path(d)
            shutil.copy2(ROOT/'packaging/windows/installer-preflight.nsh',root)
            script=root/'nsis-registry-probe.nsi'
            shutil.copy2(ROOT/'tests/fixtures/nsis-registry-probe.nsi',script)
            result=subprocess.run([compiler,str(script)],cwd=root,capture_output=True,
                                  text=True,encoding='utf-8',errors='replace',timeout=120)
            self.assertEqual(result.returncode,0,result.stdout+result.stderr)
            key='Software\\MarketForgeEnumerationTest-'+uuid.uuid4().hex
            with winreg.CreateKey(winreg.HKEY_CURRENT_USER,key):
                pass
            try:
                for names in ((),('MarketForge-current','Unrelated')):
                    with self.subTest(names=names):
                        for name in names:
                            with winreg.CreateKey(winreg.HKEY_CURRENT_USER,key+'\\'+name):
                                pass
                        diagnostic=root/f'count-{len(names)}.log'
                        env={**os.environ,'MF_TEST_REGISTRY_KEY':key,
                             'MF_TEST_DIAGNOSTIC':str(diagnostic)}
                        result=subprocess.run([str(root/'nsis-registry-probe.exe'),'/S'],
                                              cwd=root,env=env,timeout=15)
                        self.assertEqual(result.returncode,0)
                        lines=diagnostic.read_text(encoding='utf-16-le').splitlines()
                        self.assertEqual(lines[-1],f'completed: {len(names)}')
                        self.assertCountEqual(lines[:-1],names)
            finally:
                for name in ('MarketForge-current','Unrelated'):
                    try:
                        winreg.DeleteKey(winreg.HKEY_CURRENT_USER,key+'\\'+name)
                    except FileNotFoundError:
                        pass
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER,key)

    @unittest.skipUnless(sys.platform=='win32' or shutil.which('makensis') or shutil.which('makensis.exe'),'NSIS compiler required')
    def test_real_windows_installer_compiles_and_preserves_user_data(self):
        with tempfile.TemporaryDirectory(prefix='MarketForge ü space ') as d:
            root=Path(d);lock,native,python=self.fixture(root,'windows')
            filename=pack.package(lock,native,python,root/'package','windows')
            self.assertEqual(filename.read_bytes()[:2],b'MZ')
            uninstall=(root/'package/nsis/uninstall-files.nsh').read_text()
            self.assertNotIn('RMDir /r',uninstall)
            self.assertNotIn('LOCALAPPDATA',uninstall)
            self.assertNotIn('MarketData',uninstall)

    def test_mixed_python_baseline_is_rejected_before_installer(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);lock,native,python=self.fixture(root)
            report=next(python.rglob('marketforge-versions.json'));mf.write(report,{'version':'wrong'})
            with self.assertRaisesRegex(ValueError,'Mixed Python baselines'):pack.package(lock,native,python,root/'package','linux')
            self.assertFalse((root/'package/summary.json').exists())

    def test_real_install_in_new_user_venv_and_idempotent_reuse(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);lock,native,python=self.fixture(root)
            payload=root/'payload';pack.native_payload(lock,native,payload,'linux');config=pack.python_payload(lock,python,payload,'linux')
            before={p:pack.sha(p) for p in payload.rglob('*') if p.is_file()}
            environment={'XDG_DATA_HOME':str(root/'data'),'LOCALAPPDATA':str(root/'local')}
            with patch.dict(os.environ,environment),patch.object(bootstrap.os,'geteuid',return_value=1000,create=True):
                config=bootstrap.configuration(payload)
                first=bootstrap.setup(payload,config,'base');second=bootstrap.setup(payload,config,'base')
                self.assertEqual(first,second);self.assertTrue((first/'marketforge-environment.json').is_file())
                entry=next(iter(config['entry_points']));self.assertEqual(bootstrap.run(payload,config,entry,['--version']),0)
                interpreter=first/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
                subprocess.run([str(interpreter),'-I','-c','import sys,site;assert sys.prefix!=sys.base_prefix;assert not site.ENABLE_USER_SITE'],check=True)
            self.assertEqual(before,{p:pack.sha(p) for p in payload.rglob('*') if p.is_file()})

    def test_zip_traversal_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);archive=root/'unsafe.zip'
            with zipfile.ZipFile(archive,'w') as z:z.writestr('../escape','bad')
            with self.assertRaisesRegex(ValueError,'Unsafe ZIP'):pack.extract(archive,root/'out')
            self.assertFalse((root/'escape').exists())


if __name__=='__main__':unittest.main()
