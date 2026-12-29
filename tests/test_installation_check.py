from dsl_release_fixture import write_dsl_zip, write_dsl_attestation
import importlib.util
import io
from contextlib import redirect_stdout
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path);m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
check=load('installation_check',ROOT/'tools/check_installation.py')
reader=load('suite_reader',ROOT/'tools/read_suite.py');mf=check.mf


class RunnerAndInstallationTests(unittest.TestCase):
    def manifest(self):
        value=mf.read(ROOT/'suite.json');value['version']='v1.0.0-rc1'
        value['verification']={'upgrade_from':None};value.pop('inference_backends',None);value.pop('runtime_layout',None);value["build"].pop("dukascopy_qualification_source", None);value["build"].pop("external_runtime_source", None);value["build"].pop("component_test_policy", None);value["build"].pop("workspace_source", None);return value

    def lock(self):return mf.freeze(self.manifest(),'a'*40,lambda repo,ref:'b'*40)

    def test_changed_manifest_labels_reach_all_matrices_and_control_jobs(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'custom.json';value=self.manifest()
            value['build'].update(linux_runner='ubuntu-26.04',windows_runner='windows-2025')
            mf.write(path,value);result=reader.configuration(path)
            self.assertEqual(result['linux_runner'],'ubuntu-26.04')
            lock=mf.freeze(value,'a'*40,lambda repo,ref:'b'*40);outputs=mf.outputs(lock)
            self.assertEqual(outputs['linux_runner'],result['linux_runner'])
            self.assertEqual(outputs['windows_runner'],'windows-2025')
            self.assertEqual(json.loads(outputs['python_matrix'])['os'],['ubuntu-26.04','windows-2025'])
            self.assertEqual(json.loads(outputs['cpp_matrix'])['os'],['ubuntu-26.04','windows-2025'])
            self.assertEqual(json.loads(outputs['package_matrix'])['include'][0]['os'],'ubuntu-26.04')
        for path in (ROOT/'.github/workflows').glob('*.yml'):
            for line in path.read_text().splitlines():
                if line.strip().startswith('runs-on:'):
                    if path.name=='read-suite.yml':self.assertEqual(line.strip(),'runs-on: ubuntu-latest')
                    else:self.assertIn('${{',line,str(path))
        for filename in ('build-python','build-cpp','build-suite','release-suite'):
            text=(ROOT/f'.github/workflows/{filename}.yml').read_text()
            self.assertIn('uses: ./.github/workflows/read-suite.yml',text)
            self.assertIn('needs.config.outputs.linux_runner',text)
        suite=(ROOT/'.github/workflows/build-suite.yml').read_text()
        self.assertIn('needs: [draft, python-release, cpp-release, dsl-release, packages-release, verify-release]',suite)
        self.assertNotIn('pull_request:',suite)

    def test_upgrade_contract_rejects_rc_same_and_future_versions(self):
        value=self.manifest();value['version']='v2.0.0-rc6'
        for previous in ('v1.0.0-rc1','v2.0.0','v3.0.0','latest',''):
            value['verification']['upgrade_from']=previous
            with self.assertRaises(ValueError):mf.validate(value)
        value['verification']['upgrade_from']='v1.9.9';mf.validate(value)

    def test_nsis_special_final_arguments_remain_unquoted(self):
        root=Path('C:/Program Files/MarketForge/v1.0.0-rc1')
        cmd=check.nsis_command('C:/Setup Files/setup.exe',['/S','/PYTHON=C:/Python Files/python.exe'],root)
        self.assertTrue(cmd.startswith('"C:/Setup Files/setup.exe" /S '))
        self.assertTrue(cmd.endswith(' /D='+str(root)))
        self.assertNotIn('"/D=',cmd)
        self.assertIn('/PYTHON="C:/Python Files/python.exe"',cmd)
        self.assertTrue(check.nsis_command(root/'Uninstall.exe',['/S'],root,True).endswith(' _?='+str(root)))

    def test_windows_cmd_launcher_uses_outer_quotes_without_backslash_escaping(self):
        result=check.cmd_command('C:/Windows/cmd.exe','C:/Program Files/MarketForge/bin/mt5-probe.cmd','--version')
        self.assertEqual(result,'C:/Windows/cmd.exe /d /s /c ""C:/Program Files/MarketForge/bin/mt5-probe.cmd" --version"')

    def test_environment_cleans_build_paths_and_uses_disposable_home(self):
        with patch.dict(os.environ,{'HOME':'unchanged','PYTHONPATH':'source','LD_LIBRARY_PATH':'build','QT_PLUGIN_PATH':'sdk','VIRTUAL_ENV':'old','MARKETFORGE_HOME':'dev','MARKETFORGE_INFERENCE_BACKEND':'pytorch'}):
            result=check.environment(Path('/tmp/validation'),False)
        self.assertEqual(result['HOME'],str(Path('/tmp/validation')/'User data ü'))
        self.assertNotIn('MARKETFORGE_HOME',result);self.assertNotIn('MARKETFORGE_INFERENCE_BACKEND',result)
        self.assertNotIn('PYTHONPATH',result);self.assertNotIn('LD_LIBRARY_PATH',result)
        self.assertNotIn('QT_PLUGIN_PATH',result);self.assertNotIn('VIRTUAL_ENV',result)
        self.assertIn('ü',result['XDG_DATA_HOME'])
        self.assertEqual(result['QT_QPA_PLATFORM'],'offscreen')

    def test_windows_environment_preserves_shell_profile(self):
        with patch.dict(os.environ,{'USERPROFILE':'real-profile','APPDATA':'real-roaming'}):
            env=check.environment(Path('/tmp/validation'),True)
        self.assertEqual(env['USERPROFILE'],'real-profile')
        self.assertEqual(env['APPDATA'],'real-roaming')
        self.assertEqual(env['LOCALAPPDATA'],str(Path('/tmp/validation')/'User data ü'))

    @unittest.skipUnless(sys.platform=='win32','Windows shell API')
    def test_windows_programs_ignores_appdata_override(self):
        original=check.windows_programs()
        with patch.dict(os.environ,{'APPDATA':str(original/'not-the-shell-folder')}):
            self.assertEqual(check.windows_programs(),original)
        self.assertTrue(original.is_absolute())

    def test_cleanup_failure_does_not_mask_primary_error(self):
        class Broken(check.Verification):
            def execute(self):raise ValueError('primary failure')
        with tempfile.TemporaryDirectory() as d:
            path=Path(d);lock=self.lock();lock['build']['tool_python']=f'{sys.version_info.major}.{sys.version_info.minor}'
            mf.write(path/'lock.json',lock)
            args=['check_installation','--lock',str(path/'lock.json'),'--installers',str(path/'in'),
                  '--output',str(path/'out'),'--execute']
            with patch.object(check,'Verification',Broken),patch.object(sys,'argv',args),patch.dict(os.environ,{'GITHUB_ACTIONS':'true','RUNNER_ENVIRONMENT':'github-hosted'}),patch.object(check,'remove_test_tree',side_effect=PermissionError('cleanup failure')):
                with self.assertRaisesRegex(ValueError,'primary failure'):check.main()
            report=mf.read(path/'out/installation.json')
            self.assertFalse(report['success'])
            self.assertIn('primary failure',report['error'])
            self.assertIn('cleanup failure',report['cleanup_errors'][0])

    def test_native_ea_failure_reports_backend_and_is_not_masked_by_diagnostics(self):
        verification=object.__new__(check.Verification);verification.windows=True
        root=Path('program');module=Path('User data 日本/Experts/model_inference_ea.dll')
        inference=root/'Libraries/Inference/pytorch/mt5_inference.dll'
        env={'MARKETFORGE_INFERENCE_BACKEND':'pytorch'}
        with io.TextIOWrapper(io.BytesIO(),encoding='cp1252',errors='strict') as stdout, redirect_stdout(stdout):
            with patch.object(verification,'command',side_effect=RuntimeError('0xC0000409')) as run, \
                 patch.object(verification,'diagnose_ea_failure') as diagnose:
                with self.assertRaisesRegex(RuntimeError,'backend=pytorch.*0xC0000409'):
                    verification.native_ea_check(root,module,'pytorch',inference,env)
                run.assert_called_once_with([root/'bin/mt5sim-cpp.exe','ea','check',module],env=env)
                diagnose.assert_called_once_with(root/'bin/mt5sim-cpp.exe',module,'pytorch',inference,env)
            with patch.object(verification,'command',side_effect=RuntimeError('original failure')), \
                 patch.object(verification,'diagnose_ea_failure',side_effect=ValueError('diagnostic failure 日本')):
                with self.assertRaisesRegex(RuntimeError,'original failure'):
                    verification.native_ea_check(root,module,'pytorch',inference,env)
            stdout.flush()
            self.assertIn(r'diagnostic failure \u65e5\u672c',stdout.buffer.getvalue().decode('cp1252'))

    def test_ea_diagnostics_keep_original_dll_and_backend(self):
        with tempfile.TemporaryDirectory() as d:
            verification=object.__new__(check.Verification);verification.output=Path(d)
            verification.lock={}
            verification.managed_user=Path(d)/'User data 日本/MarketForge'
            module=verification.managed_user/'Experts/model_inference_ea.dll'
            module.parent.mkdir(parents=True);module.write_bytes(b'original DLL')
            root=Path(d)/'program';exe=root/'bin/mt5sim-cpp.exe'
            inference=root/'Libraries/Inference/lightgbm/mt5_inference.dll'
            env={'MARKETFORGE_INFERENCE_BACKEND':'lightgbm','PATH':'system'}
            with io.TextIOWrapper(io.BytesIO(),encoding='cp1252',errors='strict') as stdout, redirect_stdout(stdout), \
                 patch.dict(os.environ,{'SystemRoot':'C:/Windows'}), \
                 patch.object(verification,'command',return_value='OK 日本') as run:
                verification.diagnose_ea_failure(exe,module,'lightgbm',inference,env)
                stdout.flush()
                self.assertIn(r'OK \u65e5\u672c',stdout.buffer.getvalue().decode('cp1252'))
            cases=run.call_args_list[1:]
            self.assertEqual(len(cases),5)
            self.assertEqual(cases[0].args[0][3].read_bytes(),module.read_bytes())
            self.assertEqual(cases[1].args[0][3].read_bytes(),module.read_bytes())
            self.assertEqual(cases[2].kwargs['env']['MARKETFORGE_HOME'],str(verification.managed_user))
            self.assertEqual(cases[3].args[0][-2:],['--library-path',inference.parent])
            self.assertEqual(cases[4].kwargs['env']['PATH'],str(inference.parent)+';system')
            self.assertTrue(all(c.kwargs['env']['MARKETFORGE_INFERENCE_BACKEND']=='lightgbm' for c in cases))
            self.assertEqual(env,{'MARKETFORGE_INFERENCE_BACKEND':'lightgbm','PATH':'system'})

    def test_diagnostic_workflow_is_read_only_and_never_qualifies_release(self):
        workflow=(ROOT/'.github/workflows/diagnose-windows-installation.yml').read_text()
        self.assertIn('contents: write',workflow) # draft visibility
        self.assertEqual(workflow.count('GH_TOKEN:'),2)
        self.assertIn('GH_TOKEN: ${{ secrets.SUITE_READ_TOKEN || github.token }}',workflow)
        self.assertNotIn('GH_TOKEN:',workflow.split('      - name: Diagnose the exact installer without release credentials',1)[1])
        self.assertIn('--execute --diagnose-native',workflow)
        self.assertIn('--execute --diagnose-upgrade',workflow)
        self.assertIn('gh release download',workflow)
        self.assertNotIn('release_assembly.py publish',workflow)
        self.assertIn('tools/diagnose_windows_installation.py',workflow)
        source=(ROOT/'tools/diagnose_windows_installation.py').read_text()
        self.assertIn('get_lock(store,lock_path,',source)
        self.assertIn('fetch(store,lock,',source)
        self.assertNotIn('subprocess',source)
        self.assertNotIn('publish(',source)

    def test_upgrade_diagnostics_uses_existing_installers_and_only_upgrade(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);verification=object.__new__(check.Verification)
            verification.windows=True;verification.output=root/'output';verification.installers=root/'input'
            verification.lock={'version':'v1.1.0-rc24'};verification.evidence={'upgrade_from':'v1.0.0'}
            old=verification.installers/'previous-release'/mf.installer_name('v1.0.0','windows')
            old.parent.mkdir(parents=True);old.write_bytes(b'old installer')
            current=verification.installers/mf.installer_name('v1.1.0-rc24','windows')
            identity={'sha256':'locked bytes'}
            with patch.object(mf,'verify_installer_artifact',return_value=(current,identity)), \
                 patch.object(verification,'verify_upgrade') as upgrade, \
                 patch.object(verification,'fresh_install') as fresh:
                verification.execute_upgrade_diagnostics()
                upgrade.assert_called_once_with(current,'v1.1.0-rc24',previous=old.resolve())
                fresh.assert_not_called()
            self.assertEqual(verification.evidence['installer'],identity)

    def test_removeold_monitor_logs_process_before_bounded_termination(self):
        with tempfile.TemporaryDirectory() as d:
            verification=object.__new__(check.Verification);verification.output=Path(d)
            diagnostic=Path(d)/'nsis.log';diagnostic.write_text('preflight complete',encoding='utf-16-le')
            command='installer.exe /S /REMOVEOLD /D=C:/example'
            process=unittest.mock.Mock(pid=1234)
            process.wait.side_effect=[subprocess.TimeoutExpired(command,1),0]
            process.poll.side_effect=[None,0]
            killed=subprocess.CompletedProcess(['taskkill'],0,stdout='terminated',stderr='')
            with patch.object(check.subprocess,'Popen',return_value=process) as launch, \
                 patch.object(check.subprocess,'run',return_value=killed) as run, \
                 patch.object(check.time,'monotonic',side_effect=[0,0,2,2]), \
                 patch.object(verification,'upgrade_snapshot') as snapshot, \
                 patch.object(mf,'console_print') as log:
                with self.assertRaises(subprocess.TimeoutExpired):
                    verification.monitored_removeold(command,{},diagnostic,timeout=1)
            self.assertEqual(launch.call_args.args[0],command)
            self.assertNotEqual(launch.call_args.kwargs['stdout'],subprocess.PIPE)
            snapshot.assert_called_once_with(1234,diagnostic,2)
            self.assertEqual(run.call_args.args[0],['taskkill','/PID','1234','/T','/F'])
            self.assertIn('preflight complete',' '.join(str(c) for c in log.call_args_list))

    def test_nsis_timeout_retains_diagnostic_instead_of_masking_it(self):
        with tempfile.TemporaryDirectory() as d:
            verification=object.__new__(check.Verification);verification.output=Path(d)
            verification.windows=True;verification.pending={};verification.env={};verification.evidence={}
            verification.install_attempt=0
            diagnostic=Path(d)/'nsis-install-001.log'
            diagnostic.write_text('Python preflight completed',encoding='utf-16-le')
            with patch.object(verification,'command',side_effect=subprocess.TimeoutExpired('installer',1200)):
                with self.assertRaisesRegex(RuntimeError,'(?s)timed out.*Python preflight completed'):
                    verification.install(Path(d)/'installer.exe','v1.1.0-rc24',extra=('/REMOVEOLD',))

    @unittest.skipUnless(sys.platform=='win32','Windows-only installer diagnostic mode')
    def test_diagnostic_success_cannot_be_published_as_qualification(self):
        class Diagnostic(check.Verification):
            def execute_native_diagnostics(self):pass
            def execute_upgrade_diagnostics(self):pass
        for mode in ('--diagnose-native','--diagnose-upgrade'):
            with tempfile.TemporaryDirectory() as d:
                path=Path(d);lock=self.lock();lock['build']['tool_python']=f'{sys.version_info.major}.{sys.version_info.minor}'
                mf.write(path/'lock.json',lock)
                args=['check_installation','--lock',str(path/'lock.json'),'--installers',str(path/'in'),
                      '--output',str(path/'out'),'--execute',mode]
                with patch.object(check,'Verification',Diagnostic),patch.object(sys,'argv',args), \
                     patch.dict(os.environ,{'GITHUB_ACTIONS':'true','RUNNER_ENVIRONMENT':'github-hosted'}):
                    check.main()
                report=mf.read(path/'out/installation.json')
                self.assertTrue(report['diagnostics_only']);self.assertFalse(report['success'])
                self.assertFalse(mf.read(path/'out/summary.json')['success'])


    def test_missing_installer_and_wrong_version_fail_before_success(self):
        with tempfile.TemporaryDirectory() as d:
            with self.assertRaises(ValueError):check.installer_file(Path(d),'v1.0.0',True)
            file=Path(d)/'marketforge-v1.0.0-windows-x64-setup.exe';file.write_bytes(b'fixture')
            self.assertTrue(check.installer_file(Path(d),'v1.0.0',True).samefile(file))
        with self.assertRaises(ValueError):check.installed_version('v1.0.0-rc1','v1.0.0')

    def test_installation_evidence_is_required_for_assembly(self):
        # Missing actual installation evidence must block otherwise green builds.
        with tempfile.TemporaryDirectory() as d:
            lock=self.lock();artifacts=Path(d)/'cells'
            systems=(lock['build']['linux_runner'],lock['build']['windows_runner'])
            names=['marketforge-cpp-'+x for x in systems]+['marketforge-installers-'+x for x in systems]+['marketforge-validation-'+x for x in systems]
            names += ['marketforge-dsl']
            names += ['marketforge-python-'+x+'-'+v+'-'+p for x in systems for v in lock['python']['supported_versions'] for p in ('base','full')]
            report={'success':True,'version':lock['version'],'lock_digest':mf.digest(lock)}
            for name in names:
                mf.write(artifacts/name/'summary.json',report);mf.write(artifacts/name/'marketforge-versions.json',report)
                if name=='marketforge-dsl':
                    import hashlib
                    archive=artifacts/name/f"marketforge-{lock['version']}-dsl-configurations.zip"
                    write_dsl_zip(archive)
                    write_dsl_attestation(artifacts/name, lock)
                    mf.write(artifacts/name/'summary.json',{**report,'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(), 'configuration_count':32})
                if name.startswith('marketforge-python'):mf.write(artifacts/name/'environment.json',{'installed':[]})
                if name.startswith('marketforge-validation'):
                    mf.write(artifacts/name/'installation.json',{**report,'upgrade_from':None,'checks':dict.fromkeys(check.REQUIRED,True)})
            path=artifacts/('marketforge-validation-'+systems[0])/'installation.json'
            bad=mf.read(path);bad['checks']['python']=False;mf.write(path,bad)
            with self.assertRaisesRegex(ValueError,'Incomplete installation'):mf.collect(lock,artifacts,Path(d)/'out')
            bad['checks']['python']=True;bad['upgrade_from']='v0.9.0';mf.write(path,bad)
            with self.assertRaisesRegex(ValueError,'Missing required upgrade'):mf.collect(lock,artifacts,Path(d)/'out')
            bad['upgrade_from']=None;mf.write(path,bad);mf.collect(lock,artifacts,Path(d)/'out')

    def test_plan_does_not_install_or_create_output_and_execute_is_hosted_only(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d);mf.write(path/'lock.json',self.lock())
            args=[sys.executable,'-I',str(ROOT/'tools/check_installation.py'),'--lock',str(path/'lock.json'),
                  '--installers',str(path/'absent'),'--output',str(path/'output')]
            result=subprocess.run(args,check=True,capture_output=True,text=True)
            self.assertFalse(json.loads(result.stdout)['execute']);self.assertFalse((path/'output').exists())
            env=os.environ.copy();env.pop('GITHUB_ACTIONS',None);env.pop('RUNNER_ENVIRONMENT',None)
            result=subprocess.run([*args,'--execute'],env=env,capture_output=True,text=True)
            self.assertNotEqual(result.returncode,0);self.assertIn('disposable GitHub-hosted',result.stderr)
            self.assertFalse((path/'output').exists())

    def test_failed_installation_keeps_failed_report_and_always_cleans_partial_install(self):
        calls=[]
        class Broken(check.Verification):
            def execute(self):
                self.pending[self.lock['version']]=self.root(self.lock['version'])
                raise RuntimeError('installer failed during Python setup')
            def uninstall(self,version):
                calls.append(version);self.pending.pop(version)
        with tempfile.TemporaryDirectory() as d:
            path=Path(d);lock=self.lock();lock['build']['tool_python']=f'{sys.version_info.major}.{sys.version_info.minor}'
            mf.write(path/'lock.json',lock)
            args=['check_installation','--lock',str(path/'lock.json'),'--installers',str(path/'in'),
                  '--output',str(path/'out'),'--execute']
            with patch.object(check,'Verification',Broken),patch.object(sys,'argv',args),patch.dict(os.environ,{'GITHUB_ACTIONS':'true','RUNNER_ENVIRONMENT':'github-hosted'}):
                with self.assertRaisesRegex(RuntimeError,'installer failed'):check.main()
            self.assertEqual(calls,[lock['version']])
            self.assertFalse(mf.read(path/'out/summary.json')['success'])
            self.assertIn('installer failed',mf.read(path/'out/installation.json')['error'])
            self.assertFalse((path/'out/User data ü').exists())

    def test_uninstall_preserves_venv_and_user_data_and_detects_damage(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d);v=check.Verification(self.lock(),path,path)
            target=path/'User data ü/venvs/fixture';target.mkdir(parents=True)
            marker=target/'marketforge-environment.json';marker.write_text('identity')
            v.venvs=[(target,(marker,marker.read_bytes(),marker.stat().st_mtime_ns))]
            v.retained();self.assertTrue(v.checked['data_preserved'])
            marker.write_text('damaged')
            with self.assertRaisesRegex(ValueError,'changed user venv'):v.retained()


if __name__=='__main__':unittest.main()
