"""Private runtime qualification, independent of registry and system installation."""
import copy
import importlib.util
import json
from pathlib import Path, PureWindowsPath, PurePosixPath
import tempfile
import unittest
from unittest.mock import patch

from test_dukascopy_runtime import fixture_lock

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('check_installation_duka',ROOT/'tools/check_installation.py')
check=importlib.util.module_from_spec(spec);spec.loader.exec_module(check)
mf=check.mf
duka=mf.load_tool('dukascopy_runtime')


def baseline():
    manifest=mf.read(ROOT/'suite.json');manifest['verification']={'upgrade_from':None}
    lock=mf.freeze(manifest,'a'*40,lambda *_:'b'*40)
    lock['dukascopy_lock']=duka.make_record(fixture_lock(),'1.52.0')
    return lock


def fixture(root,lock,platform):
    node=root/'runtime/node';node.mkdir(parents=True)
    name='node.exe' if platform=='windows' else 'node'
    (node/name).write_bytes(b'node');(node/'LICENSE').write_bytes(b'license')
    probe={'version':'v'+lock['build']['node_runtime']['version'],
           'platform':'win32' if platform=='windows' else 'linux','arch':'x64'}
    node_record={'version':lock['build']['node_runtime']['version'],'platform':platform,
                 'archive_sha256':lock['build']['node_runtime']['sha256'][platform],
                 'files':{p.name:mf.file_sha256(p) for p in node.iterdir()}}
    mf.write(node/'runtime.json',node_record)
    project=root/'runtime/dukascopy';module=project/'node_modules/dukascopy-node'
    module.mkdir(parents=True);(module/'cli.js').write_bytes(b'cli')
    duka.write_json(project/'package-lock.json',lock['dukascopy_lock']['package_lock'])
    duka.write_json(module/'package.json',{'name':'dukascopy-node','version':'1.52.0','bin':'cli.js'})
    duka.write_json(project/'licenses.json',{'packages':{'node_modules/dukascopy-node':{
        'version':'1.52.0','installed':True,'notice_files':{},'license':'MIT','review_required':True}}})
    duka.write_json(project/'SHA256SUMS.json',{p.relative_to(project).as_posix():mf.file_sha256(p)
                    for p in project.rglob('*') if p.is_file()})
    record={'package':'dukascopy-node@1.52.0','entry':'node_modules/dukascopy-node/cli.js',
            'package_lock_source':'suite-lock','package_lock_sha256':lock['dukascopy_lock']['package_lock_sha256'],
            'license_inventory_sha256':mf.file_sha256(project/'licenses.json'),
            'file_inventory_sha256':mf.file_sha256(project/'SHA256SUMS.json')}
    duka.write_json(project/'runtime.json',record)
    return node_record,record,probe


def common_report(lock):
    return {'package':lock['dukascopy_lock']['package'],'common_version':mf.versions(lock['version'])['python'],
            'provider':'offline-js-fixture','parquet_ticks':2,**dict.fromkeys(
                ('marker_resolution','foreign_configuration_rejected','missing_node_rejected','missing_cli_rejected',
                 'isolated_child','coverage_complete','repeat_skipped','child_failure_rejected'),True)}


class DukascopyQualificationTests(unittest.TestCase):
    def test_installed_private_runtime_uses_absolute_paths_and_checks_files(self):
        for platform in ('linux','windows'):
            with self.subTest(platform=platform),tempfile.TemporaryDirectory() as directory:
                temp=Path(directory);root=temp/'Program Files ü';lock=baseline()
                node,record,probe=fixture(root,lock,platform)
                verifier=object.__new__(check.Verification);verifier.output=temp
                verifier.windows=platform=='windows';verifier.lock=lock;verifier.checked={}
                verifier.env={'PATH':'foreign','NODE_OPTIONS':'foreign','NPM_CONFIG_REGISTRY':'foreign'}
                identity=mf.private_runtime_identity(node,record)
                verifier.evidence={'installer':{'private_runtime':identity}}
                with patch.object(verifier,'command',side_effect=[json.dumps(probe),'--instrument --date-from']) as command:
                    verifier.private_runtime(root,'native_only')
                self.assertEqual(command.call_count,2)
                for call in command.call_args_list:
                    self.assertEqual(call.args[0][0],root/'runtime/node'/('node.exe' if verifier.windows else 'node'))
                    self.assertNotIn('foreign',call.kwargs['env'].values())
                    self.assertEqual(call.kwargs['env']['PATH'],str(call.kwargs['cwd']))
                self.assertEqual(command.call_args.args[0][1:], [root/'runtime/dukascopy'/record['entry'],'--help'])
                actual=verifier.evidence['private_runtime_phases']['native_only']
                mf.verify_private_runtime_probe(actual,identity,platform)
                (root/'runtime/dukascopy'/record['entry']).write_bytes(b'tampered')
                with patch.object(verifier,'command') as command:
                    with self.assertRaisesRegex(ValueError,'inventory mismatch'):
                        verifier.private_runtime(root,'fresh')
                    command.assert_not_called()

    def test_final_release_requires_private_runtime_and_common_for_every_phase(self):
        lock=baseline()
        for platform in ('linux','windows'):
            with self.subTest(platform=platform),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);node,record,probe=fixture(root,lock,platform)
                identity={'file':mf.installer_name(lock['version'],platform),'sha256':'b'*64,'payload_sha256':'c'*64,
                          'private_runtime':mf.private_runtime_identity(node,record)}
                phases={'fresh','native_only','reinstall'}
                checks=dict.fromkeys(('default_user_root','development_isolation','payload_integrity',
                                      'desktop_gui','inference_selection','private_runtime','dukascopy_common'),True)
                gui={'platform':'windows' if platform=='windows' else 'xcb','window':'shown',
                     'style':'windows11' if platform=='windows' else 'fusion'}
                if platform=='windows':
                    phases.add('custom_data_root')
                    checks.update(dict.fromkeys(('installed_sdk','example_sources','windows_shortcuts','developer_terminal',
                                                 'developer_compiler','custom_data_root','example_selection'),True))
                evidence={'success':True,'platform':probe['platform'],'installer':identity,'checks':checks,
                          'payloads':dict.fromkeys(phases,'c'*64),'desktop_gui':gui,'custom_data_root_gui':gui,
                          'private_runtime_phases':{phase:{'identity':identity['private_runtime'],'node_probe':probe,
                                                        'cli_help':True,'isolated_path':True} for phase in phases},
                          'dukascopy_common_phases':{'fresh':common_report(lock)}}
                # The Linux release controller validates native Windows paths
                # lexically, without attempting to access the remote filesystem.
                entries=['mt5-download-dukascopy-ticks','mt5-update-dukascopy-ticks','mt5-convert']
                path_type=PureWindowsPath if platform=='windows' else PurePosixPath
                install=path_type('C:/installed' if platform=='windows' else '/installed')
                user=path_type('C:/user data' if platform=='windows' else '/user data')
                target=user/'.venv'/(lock['version']+'-'+mf.digest(lock)[:16])/'3.12-base'
                scripts=target/('Scripts' if platform=='windows' else 'bin')
                native=('mt5sim-cpp','mt5sim-gui','mt5-inference-cli')
                suffix='.exe' if platform=='windows' else ''
                terminal={'prefix':str(target),'virtual_env':str(target),'cwd':str(user),'root':str(user),
                          'store':str(user/'MarketData'),'models':str(user/'Models'),'installation':str(install),
                          'sdk':None,'isolated':True,'clean_environment':True,'private_runtime_not_on_path':True,
                          'developer':False,'path_entries':[str(scripts),str(install/'bin')],'commands':{name:str((install/'bin' if name in native else scripts)/(name+suffix))
                                                       for name in ('python',*entries,*native)},
                          'dukascopy':{'package':record['package'],'private':True,
                                      'node':str(install/'runtime/node'/('node.exe' if platform=='windows' else 'node')),
                                      'cli':str(install/'runtime/dukascopy'/record['entry'])}}
                evidence['environment']={'path':str(target),'identity':{'installation_root':str(install)},'entry_points':entries}
                evidence['terminal_phases']={'fresh':terminal};checks['terminal']=True
                checks['cli']=True
                evidence['cli_phases']={'fresh':{'commands':{name:{'launcher':str(install/'bin'/(name+suffix)),
                                                                  'version':lock['version'],'help':True} for name in entries},
                                                'isolated_invocation':True,'missing_pointer_rejected':True,
                                                'foreign_pointer_rejected':True,'windows_cmd_compatible':platform=='windows'}}

                if platform=='windows':
                    custom=user/'Custom data ü'
                    key=lock['version']+'-'+mf.digest(lock)[:16]
                    def doctor(home,ready):
                        return {'version':lock['version'],'installation_root':str(install),'data_root':str(home),
                                'environment_pointer':str(home/'Config/installations'/key/'python-env.txt'),
                                'configured':ready,'status':'configured' if ready else 'not_configured',
                                'environment':str(target) if ready else None,'missing_setup_rejected':not ready}
                    evidence['windows_doctor_phases']={'fresh':doctor(user,True),'custom_data_root':doctor(custom,False)}
                    evidence['developer_terminal_phases']={'fresh':{**terminal,'developer':True,'sdk':str(install/'sdk'),
                                                                    'msvc_ready':True,'compiler_probe':True}}
                with patch.object(mf,'verify_installer_artifact',return_value=(None,identity)):
                    mf.verify_installation_evidence(lock,evidence,root,platform)
                    if platform=='windows':
                        bad=copy.deepcopy(evidence);bad['windows_doctor_phases']['custom_data_root']['missing_setup_rejected']=False
                        with self.assertRaisesRegex(ValueError,'native-only Python launch'):
                            mf.verify_installation_evidence(lock,bad,root,platform)
                    for key in ('private_runtime_phases','dukascopy_common_phases'):
                        bad=copy.deepcopy(evidence);bad[key]={}
                        with self.assertRaisesRegex(ValueError,'Missing installed Dukascopy'):
                            mf.verify_installation_evidence(lock,bad,root,platform)
                    bad=copy.deepcopy(evidence);bad['private_runtime_phases']['fresh']['node_probe']['arch']='arm64'
                    with self.assertRaisesRegex(ValueError,'private runtime qualification'):
                        mf.verify_installation_evidence(lock,bad,root,platform)
                    bad=copy.deepcopy(evidence);bad['terminal_phases']['fresh']['commands']['python']='foreign'
                    with self.assertRaisesRegex(ValueError,'Terminal command resolution'):
                        mf.verify_installation_evidence(lock,bad,root,platform)
                    bad=copy.deepcopy(evidence);bad['terminal_phases']['fresh']['path_entries'].append('.')
                    with self.assertRaisesRegex(ValueError,'Terminal PATH qualification'):
                        mf.verify_installation_evidence(lock,bad,root,platform)
                    bad=copy.deepcopy(evidence);bad['cli_phases']={}
                    with self.assertRaisesRegex(ValueError,'Missing installed CLI qualification phases'):
                        mf.verify_installation_evidence(lock,bad,root,platform)
                    bad=copy.deepcopy(evidence);bad['cli_phases']['fresh']['commands']['mt5-convert']['launcher']='foreign'
                    with self.assertRaisesRegex(ValueError,'Installed CLI entry-point qualification mismatch'):
                        mf.verify_installation_evidence(lock,bad,root,platform)
                    bad=copy.deepcopy(evidence);bad['cli_phases']['fresh']['foreign_pointer_rejected']=False
                    with self.assertRaisesRegex(ValueError,'Incomplete installed CLI'):
                        mf.verify_installation_evidence(lock,bad,root,platform)
                    bad=copy.deepcopy(evidence);bad['terminal_phases']={}
                    with self.assertRaisesRegex(ValueError,'Missing terminal qualification phases'):
                        mf.verify_installation_evidence(lock,bad,root,platform)
                    bad=copy.deepcopy(evidence);bad['dukascopy_common_phases']['fresh']['repeat_skipped']=False
                    with self.assertRaisesRegex(ValueError,'Common/Dukascopy'):
                        mf.verify_installation_evidence(lock,bad,root,platform)

    def test_common_qualification_requires_real_installed_interpreter_and_unique_report(self):
        lock=baseline()
        verifier=object.__new__(check.Verification);verifier.lock=lock;verifier.checked={}
        verifier.evidence={'payloads':{'fresh':'checksum'}};verifier.env={'MARKETFORGE_INSTALL_ROOT':'foreign','PATH':'system'}
        report=common_report(lock);exe=Path('venv/bin/python');root=Path('installed ü')
        with patch.object(verifier,'command',return_value='[DUKASCOPY_COMMON] '+json.dumps(report)) as command:
            verifier.dukascopy_common(exe,{'python_version':report['common_version']},root)
        self.assertEqual(command.call_args.args[0][:4],[exe,'-X','utf8','-I'])
        self.assertNotIn('MARKETFORGE_INSTALL_ROOT',command.call_args.kwargs['env'])
        self.assertEqual(verifier.evidence['dukascopy_common_phases']['fresh'],report)
        with patch.object(verifier,'command',return_value='unexpected'):
            with self.assertRaisesRegex(ValueError,'Missing unique'):
                verifier.dukascopy_common(exe,{'python_version':report['common_version']},root)


if __name__=='__main__':unittest.main()
