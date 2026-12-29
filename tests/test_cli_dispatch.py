"""Managed public launcher contract; real isolated venv, no provider or pip."""
import csv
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
from component_metadata_fixture import freeze_with_runtime

ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

pack=load('package_cli',ROOT/'tools/package_suite.py')
bootstrap=load('bootstrap_cli',ROOT/'packaging/python/setup.py')
mf=pack.mf
ENTRY='mt5-cli-fixture'


class CliDispatchTests(unittest.TestCase):
    def fixture(self,base):
        root=base/'Installed CLI ü';user=base/'User data ü';caller=base/'Caller ü';caller.mkdir()
        foreign=base/'foreign';(foreign/'bin').mkdir(parents=True)
        manifest=mf.read(ROOT/'suite.json')
        lock=freeze_with_runtime(mf, manifest,'a'*40,lambda *_:'b'*40)
        minor=f'{sys.version_info.major}.{sys.version_info.minor}'
        config={'runtime_layout':mf.MANAGED_LAYOUT,'version':lock['version'],'lock_digest':mf.digest(lock),
                'supported_versions':[minor],'python_version':mf.versions(lock['version'])['python'],
                'dukascopy_node':lock['build']['dukascopy_node'],'entry_points':{ENTRY:'mt5-cli-fixture'},
                'wheels':[{'name':'mt5-cli-fixture','component':'common_py'}]}
        config['workspace_layout']=lock['workspace_layout']
        config['python_environment']=mf.workspace.python_environment_projection(lock)
        mf.write(root/'suite.lock.json',lock)
        mf.write(root/'python/distribution.json',config)
        for name in ('setup.py','workspace_layout.py'):
            shutil.copy2(ROOT/'packaging/python'/name,root/'python'/name)
        env={**os.environ,'MARKETFORGE_HOME':str(user),'MARKETFORGE_INSTALL_ROOT':str(foreign),
             'MT5_ROOT':str(foreign),'MT5_STORE':str(foreign),'MT5_PROJECTS':str(foreign),
             'MT5SIM_FILES_ROOT':str(foreign),'MT5_SOURCE':'foreign','VIRTUAL_ENV':str(foreign),
             'CONDA_PREFIX':str(foreign),'PYTHONPATH':str(foreign),'NODE_OPTIONS':'--foreign',
             'NPM_CONFIG_REGISTRY':'foreign','QT_PLUGIN_PATH':str(foreign)}
        env['PATH']=os.pathsep.join([str(foreign/'bin'),'.',env.get('PATH',os.defpath)])
        with patch.dict(os.environ,env,clear=True):
            target=bootstrap.venv_root(config)/(minor+'-base')
            venv.EnvBuilder(with_pip=False).create(target)
            pointer=bootstrap.pointer(config);pointer.parent.mkdir(parents=True);pointer.write_text(str(target),encoding='utf-8')
        marker={'version':config['version'],'lock_digest':config['lock_digest'],'python':minor,
                'profile':'base','installation_root':str(root.resolve())}
        mf.write(target/'marketforge-environment.json',marker)
        site=target/('Lib/site-packages' if os.name=='nt' else 'lib/python'+minor+'/site-packages')
        dist=site/('mt5_cli_fixture-'+config['python_version']+'.dist-info');dist.mkdir()
        (dist/'METADATA').write_text('Metadata-Version: 2.1\nName: mt5-cli-fixture\nVersion: '+config['python_version']+'\n',encoding='utf-8')
        (dist/'entry_points.txt').write_text('[console_scripts]\n'+ENTRY+' = cli_fixture:main\n',encoding='utf-8')
        info={'component':'common_py','commit':lock['components']['common_py']['commit'],
              'suite_commit':lock['suite_commit'],'version':config['version'],
              'python_version':config['python_version'],'lock_digest':config['lock_digest']}
        mf.write(site/'marketforge_build/common_py.json',info)
        with (dist/'RECORD').open('w',encoding='utf-8',newline='') as stream:
            csv.writer(stream).writerow(['marketforge_build/common_py.json','',''])
        (site/'cli_fixture.py').write_text(
            'import os,sys,json,site\n'
            'def main():\n'
            '    if sys.argv[1:]==["--version"]:\n'
            '        print('+repr(config['version'])+'); return 0\n'
            '    if sys.argv[1:]==["--help"]:\n'
            '        print("fixture help"); return 0\n'
            '    print(json.dumps({"argv":sys.argv,"cwd":os.getcwd(),"prefix":sys.prefix,'
            '"isolated":bool(sys.flags.isolated and not site.ENABLE_USER_SITE),'
            '"env":{k:os.environ.get(k) for k in ("MT5_ROOT","MT5_STORE","MT5_PROJECTS","MT5_SOURCE",'
            '"MT5SIM_FILES_ROOT","VIRTUAL_ENV","CONDA_PREFIX","PYTHONPATH","NODE_OPTIONS",'
            '"NPM_CONFIG_REGISTRY","QT_PLUGIN_PATH","MARKETFORGE_INSTALL_ROOT","PATH")}}))\n'
            '    print("fixture stderr",file=sys.stderr)\n'
            '    return 23\n',encoding='utf-8')
        pack.launchers(root,config,'windows' if os.name=='nt' else 'linux')
        if os.name=='nt':
            pack.compile_cli_launchers(root,config)
            launcher=root/'bin'/(ENTRY+'.exe')
        else:
            shim=base/'bootstrap';shim.mkdir()
            (shim/('python'+minor)).symlink_to(sys.executable)
            env['PATH']=str(shim)+os.pathsep+env['PATH']
            launcher=root/'bin'/ENTRY
        return root,user,caller,foreign,target,marker,pointer,site,info,env,launcher,config

    def test_real_public_cli_preserves_arguments_cwd_and_exit_status(self):
        with tempfile.TemporaryDirectory() as d:
            base=Path(d)
            root,user,caller,foreign,target,marker,pointer,site,info,env,launcher,config=self.fixture(base)
            argv=['--','a b','Grüße 日本','','"quoted"','literal&pipe|','trailing\\','--option=value']
            if os.name=='nt':
                with launcher.open('rb') as stream:
                    header=stream.read(64);stream.seek(struct.unpack_from('<I',header,60)[0]);pe=stream.read(94)
                self.assertEqual(header[:2],b'MZ');self.assertEqual(pe[:4],b'PE\0\0')
                self.assertEqual(struct.unpack_from('<H',pe,4)[0],0x8664)
                self.assertEqual(struct.unpack_from('<H',pe,92)[0],3) # console subsystem
            else:
                # The Debian public symlink must identify the physical installation.
                public=base/ENTRY;public.symlink_to(launcher);launcher=public
            result=subprocess.run([launcher,*argv],env=env,cwd=caller,text=True,encoding='utf-8',capture_output=True,timeout=60)
            self.assertEqual(result.returncode,23,result.stderr)
            data=json.loads(result.stdout)
            self.assertEqual(data['argv'],[ENTRY,*argv])
            self.assertEqual(Path(data['cwd']).resolve(),caller.resolve())
            self.assertEqual(Path(data['prefix']).resolve(),target.resolve())
            self.assertTrue(data['isolated'])
            # Windows runners may expose the temporary directory using its
            # 8.3 alias while the native launcher returns the long pathname.
            for key,expected in [('MT5_ROOT',user),('MT5_STORE',user/'MarketData'),
                                 ('MARKETFORGE_INSTALL_ROOT',root)]:
                actual=Path(data['env'][key])
                self.assertTrue(actual.is_absolute(),key)
                self.assertEqual(actual.resolve(),expected.resolve(),key)
            for key in ('MT5_PROJECTS','MT5SIM_FILES_ROOT','MT5_SOURCE','CONDA_PREFIX','PYTHONPATH',
                        'NODE_OPTIONS','NPM_CONFIG_REGISTRY','QT_PLUGIN_PATH'):
                self.assertIsNone(data['env'][key])
            parts=[Path(part) for part in data['env']['PATH'].split(os.pathsep)]
            self.assertTrue(all(part.is_absolute() for part in parts))
            self.assertFalse(any(part.resolve().is_relative_to(foreign.resolve()) for part in parts))
            self.assertIn('fixture stderr',result.stderr)
            self.assertEqual(env['MT5_ROOT'],str(foreign))
            if os.name=='nt':
                cmd=load('check_cli',ROOT/'tools/check_installation.py')
                result=subprocess.run(cmd.cmd_command(os.environ['ComSpec'],root/'bin'/(ENTRY+'.cmd'),'--version'),
                                      env=env,cwd=caller,text=True,encoding='utf-8',capture_output=True,timeout=60)
                self.assertEqual(result.returncode,0,result.stderr)
                self.assertEqual(result.stdout.strip(),config['version'])

    def test_dispatch_rejects_missing_foreign_pointer_and_wrong_wheel_identity(self):
        with tempfile.TemporaryDirectory() as d:
            root,user,caller,foreign,target,marker,pointer,site,info,env,launcher,config=self.fixture(Path(d))
            def failed(message):
                result=subprocess.run([launcher,'--version'],env=env,cwd=caller,text=True,encoding='utf-8',
                                      capture_output=True,timeout=60)
                self.assertNotEqual(result.returncode,0,result.stdout)
                self.assertIn(message,result.stderr)
            pointer.unlink();failed('Python tools are not configured')
            pointer.write_text(str(foreign),encoding='utf-8');failed('Environment pointer escaped')
            pointer.write_text(str(target),encoding='utf-8')
            mf.write(target/'marketforge-environment.json',{**marker,'installation_root':str(foreign)})
            failed('another installation directory')
            mf.write(target/'marketforge-environment.json',marker)
            mf.write(site/'marketforge_build/common_py.json',{**info,'commit':'f'*40})
            failed('another Suite baseline')
            mf.write(site/'marketforge_build/common_py.json',info)
            dist=next(site.glob('mt5_cli_fixture-*.dist-info'))
            hidden=dist.with_suffix('.hidden');dist.rename(hidden)
            failed('Missing installed CLI distribution')
            hidden.rename(dist)
            good=subprocess.run([launcher,'--version'],env=env,cwd=caller,text=True,encoding='utf-8',
                                capture_output=True,timeout=60)
            self.assertEqual(good.returncode,0,good.stderr)
            self.assertEqual(good.stdout.strip(),config['version'])

    def test_console_launcher_compiled_once_and_copied_under_cli_names(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);payload=root/'payload';(payload/'bin').mkdir(parents=True)
            compiler=root/'Windows/Microsoft.NET/Framework64/v4.0.30319/csc.exe'
            compiler.parent.mkdir(parents=True);compiler.touch()
            config={'entry_points':{'mt5-x':'fixture','mt5-y':'fixture'}}
            def compile_(args,**kwargs):
                output=next(arg[5:] for arg in args if arg.startswith('/out:'))
                Path(output).write_bytes(b'PE fixture')
            with patch.dict(os.environ,{'SystemRoot':str(root/'Windows')}),patch.object(pack.subprocess,'run',side_effect=compile_) as run:
                pack.compile_cli_launchers(payload,config)
            run.assert_called_once()
            self.assertIn('/target:exe',run.call_args.args[0])
            self.assertIn(str(ROOT/'packaging/windows/launcher-common.cs'),run.call_args.args[0])
            self.assertEqual((payload/'bin/mt5-x.exe').read_bytes(),(payload/'bin/mt5-y.exe').read_bytes())


if __name__=='__main__':unittest.main()
