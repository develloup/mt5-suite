"""Suite contract: pinned installed component execution and actual consumer replay."""
import base64
import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch, Mock

from test_data_manager_distribution import check, mf, ROOT
from component_metadata_fixture import freeze_with_runtime


def baseline(upgrade=False):
    manifest=mf.read(ROOT/'suite.json')
    manifest['verification']={'upgrade_from':'v1.0.0' if upgrade else None}
    return freeze_with_runtime(mf,manifest,'a'*40,lambda *_:'b'*40)


def handoff():
    # Synthetic consumer contract; no assumptions about Common's test data.
    return {'store':'opaque-store','provider':'fixture-provider','symbol':'TEST',
            'timeframe':'M5','calendar':'utc','day':'2026-03-10','ticks':17,'bars':3}


def gui(platform):
    return {'platform':'windows' if platform=='windows' else 'xcb',
            'style':'windows11' if platform=='windows' else 'fusion',
            'window':'shown','icon':True}


def evidence(lock,platform):
    expected={k:handoff()[k] for k in ('ticks','bars')}
    return {'gui':gui(platform),'component_test':{
                'source':mf.data_manager_component_test_identity(lock),
                'common_version':mf.versions(lock['version'])['python'],'passed':True},
            'integration':{'expected':expected,'replay':{'status':'completed',**expected}}}


class DataManagerQualificationTests(unittest.TestCase):
    def test_pinned_source_selection_and_checksum(self):
        fetch=mf.load_tool('fetch_data_manager_qualification')
        data=b'print("offline fixture")\n';blob=hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
        for historical in (False,True):
            lock=baseline()
            if historical:
                lock['build'].pop('data_manager_qualification_source')
                source={'repository':'suite/repo','commit':lock['suite_commit'],'path':'tools/check_data_manager.py'}
            else:source=mf.data_manager_component_test_identity(lock)
            response={'type':'file','path':source['path'],'encoding':'base64',
                      'content':base64.b64encode(data).decode(),'sha':blob}
            with self.subTest(historical=historical),tempfile.TemporaryDirectory() as name:
                output=Path(name)/'qualification.py'
                entry=lock['components']['common_py']
                metadata_endpoint=f"repos/{entry['repository']}/contents/pyproject.toml?ref={entry['commit']}"
                source_endpoint=f"repos/{source['repository']}/contents/{source['path']}?ref={source['commit']}"
                def metadata(export=True):
                    raw=b'[project]\nname="mt5-trading-common"\n'
                    if export:raw+=b'[project.scripts]\nmt5-data-manager="fixture:main"\n'
                    return {'type':'file','path':'pyproject.toml','encoding':'base64',
                            'content':base64.b64encode(raw).decode(),
                            'sha':hashlib.sha1(f'blob {len(raw)}\0'.encode()+raw).hexdigest()}
                def load(request,recipe=response):
                    if historical and request==[metadata_endpoint]:return metadata()
                    self.assertEqual(request,[source_endpoint]);return recipe
                loader=Mock(side_effect=load)
                self.assertTrue(fetch.fetch(lock,output,'suite/repo',loader=loader))
                endpoints=[metadata_endpoint,source_endpoint] if historical else [source_endpoint]
                self.assertEqual([call.args[0][0] for call in loader.call_args_list],endpoints)
                self.assertEqual(output.read_bytes(),data)
                for invalid in ({**response,'sha':'0'*40},{**response,'path':'foreign.py'},
                                {**response,'type':'symlink'}):
                    with self.assertRaises(ValueError):
                        fetch.fetch(lock,output,'suite/repo',loader=lambda req:load(req,invalid))
                if historical:
                    loader=Mock(return_value=metadata(export=False))
                    self.assertFalse(fetch.fetch(lock,output,'suite/repo',loader=loader))
                    loader.assert_called_once_with([metadata_endpoint])
                    self.assertFalse(output.exists())

    def test_handoff_accepts_only_existing_relative_store(self):
        helper=mf.load_tool('check_data_manager')
        with tempfile.TemporaryDirectory() as name:
            root=Path(name).resolve();scenario=handoff();store=root/scenario['store'];store.mkdir()
            self.assertEqual(helper.validate_handoff(root,scenario),store)
            for field,value in (('store','.'),('store','../outside'),('store',str(store)),
                                ('store','C:/outside'),('store',r'\outside'),('store','missing'),
                                ('ticks',True),('ticks',0),('bars',-1),('bars','3'),
                                ('day','2026-02-31'),('provider','')):
                with self.subTest(field=field,value=value),self.assertRaises((ValueError,RuntimeError)):
                    helper.validate_handoff(root,{**scenario,field:value})

    def test_current_evidence_requires_source_and_matching_counts_without_component_internals(self):
        for platform in ('linux','windows'):
            lock=baseline();report=evidence(lock,platform)
            mf.verify_data_manager_gui(report,platform,lock)
            for key,field,value in (('component_test','source',{}),('component_test','passed',False),
                                    ('component_test','common_version','foreign'),('gui','platform','offscreen'),
                                    ('gui','icon',False),('gui','window','hidden'),
                                    ('integration','replay',{'status':'completed','ticks':17,'bars':2}),
                                    ('integration','expected',{'ticks':0,'bars':0})):
                with self.subTest(platform=platform,field=field):
                    bad=copy.deepcopy(report);bad[key][field]=value
                    with self.assertRaises(ValueError):mf.verify_data_manager_gui(bad,platform,lock)
            for missing in report:
                bad=copy.deepcopy(report);del bad[missing]
                with self.assertRaises(ValueError):mf.verify_data_manager_gui(bad,platform,lock)
            # Never reinterpret a current receipt as a historical report or vice versa.
            historical=copy.deepcopy(lock);historical['build'].pop('data_manager_qualification_source')
            with self.assertRaises(ValueError):mf.verify_data_manager_gui(report,platform,historical)

    def test_fresh_and_upgrade_component_evidence_mandatory(self):
        for upgrade in (False,True):
            lock=baseline(upgrade)
            report=evidence(lock,'linux')
            phases={'fresh':report,**({'upgrade':report} if upgrade else {})}
            result={'checks':{'data_manager_gui':True},
                    'environment':{'entry_points':['mt5-data-manager']},'data_manager_gui_phases':phases}
            mf.verify_data_manager_phases(lock,result,'linux')
            for key in ('checks','environment','data_manager_gui_phases'):
                bad=copy.deepcopy(result);del bad[key]
                with self.assertRaisesRegex(ValueError,'Missing installed Data Manager'):
                    mf.verify_data_manager_phases(lock,bad,'linux')
            for phase in phases:
                bad=copy.deepcopy(result);del bad['data_manager_gui_phases'][phase]
                with self.assertRaisesRegex(ValueError,'Missing installed Data Manager'):
                    mf.verify_data_manager_phases(lock,bad,'linux')

    def test_qualification_runs_pinned_component_and_replays_its_store(self):
        for windows in (False,True):
            platform='windows' if windows else 'linux'
            with self.subTest(platform=platform),tempfile.TemporaryDirectory() as name:
                root=Path(name).resolve();lock=baseline(upgrade=True);version=mf.versions(lock['version'])['python']
                verifier=object.__new__(check.Verification);verifier.lock=lock;verifier.windows=windows
                verifier.checked={};verifier.evidence={'payloads':{'fresh':'identity'}}
                verifier.env={'GH_TOKEN':'secret','GITHUB_TOKEN':'secret','QT_QPA_PLATFORM':'offscreen',
                              'MARKETFORGE_INSTALL_ROOT':'foreign','MT5_STORE':'foreign'}
                verifier.managed_user=root/'user';source=root/'pinned.py';source.touch();verifier.data_manager_test=source
                executable=root/'installed-python';installation=root/'installed-program'
                component={'common_version':version,'gui':gui(platform),'scenario':handoff(),
                           'arbitrary_component_diagnostics':{'items':100}}
                workspaces=[]
                def command(args,**kwargs):
                    self.assertNotIn('GH_TOKEN',kwargs['env']);self.assertNotIn('GITHUB_TOKEN',kwargs['env'])
                    self.assertNotIn('MARKETFORGE_INSTALL_ROOT',kwargs['env'])
                    if source in args:
                        self.assertIn(executable,args);self.assertIn('-I',args)
                        self.assertEqual(args[0]=='xvfb-run',not windows)
                        self.assertEqual(kwargs['env']['QT_QPA_PLATFORM'],component['gui']['platform'])
                        workspace=Path(args[args.index('--root')+1]);workspaces.append(workspace)
                        store=workspace/component['scenario']['store'];store.mkdir()
                        (store/'sentinel').write_text('component data')
                        return '[DATA_MANAGER_COMPONENT_TEST] '+json.dumps(component)
                    workspace=workspaces[-1];store=workspace/component['scenario']['store']
                    self.assertEqual(args[0],str(installation/'bin'/('mt5sim-cpp.exe' if windows else 'mt5sim-cpp')))
                    self.assertEqual(args[args.index('--market-data-dir')+1],str(store))
                    self.assertEqual(args[args.index('--market-data-provider')+1],component['scenario']['provider'])
                    self.assertEqual(args[args.index('--symbol')+1],component['scenario']['symbol'])
                    self.assertEqual(args[args.index('--timeframe')+1],component['scenario']['timeframe'])
                    self.assertEqual(args[args.index('--start')+1],'10.03.2026')
                    self.assertEqual(kwargs['cwd'],workspace)
                    self.assertEqual((store/'sentinel').read_text(),'component data')
                    self.assertEqual(kwargs['env']['MT5_STORE'],str(store))
                    output=Path(args[args.index('--output-dir')+1]);output.mkdir()
                    mf.write(output/'report.json',{'status':'completed','exit_code':0})
                    mf.write(output/'inputs.json',{'effective':{'data':{'root_dir':str(workspace),
                        'market_data_dir':str(store),'market_data_source':component['scenario']['provider']}}})
                    return 'Ticks processed : 17\nBars processed : 3\n'
                with patch.object(verifier,'command',side_effect=command) as run:
                    verifier.data_manager_gui(executable,{'python_version':version},installation)
                    verifier.evidence['payloads']['upgrade']='identity'
                    verifier.data_manager_gui(executable,{'python_version':version},installation)
                self.assertEqual(run.call_count,4)
                self.assertEqual(verifier.evidence['data_manager_gui_phases'],
                                 {'fresh':evidence(lock,platform),'upgrade':evidence(lock,platform)})
                self.assertTrue(verifier.checked['data_manager_gui'])
                self.assertTrue(all(not path.exists() for path in workspaces))
                verifier.checked.clear();verifier.evidence.clear()
                for output in ('missing','[DATA_MANAGER_COMPONENT_TEST] '+json.dumps({**component,'common_version':'foreign'})):
                    with patch.object(verifier,'command',return_value=output) as run:
                        with self.assertRaises(ValueError):
                            verifier.data_manager_gui(executable,{'python_version':version},installation)
                        self.assertEqual(run.call_count,1)
                with patch.object(verifier,'command',side_effect=RuntimeError('component failed')):
                    with self.assertRaisesRegex(RuntimeError,'component failed'):
                        verifier.data_manager_gui(executable,{'python_version':version},installation)
                self.assertFalse(verifier.checked)
                source.unlink()
                with self.assertRaisesRegex(ValueError,'Missing pinned'):
                    verifier.data_manager_gui(executable,{'python_version':version},installation)

    def test_combined_fetch_stops_on_first_failed_recipe(self):
        fetch=mf.load_tool('fetch_qualification_sources')
        lock=baseline()
        with patch.object(fetch.mf,'validate',return_value=lock),patch.object(fetch.mf,'read',return_value=lock), \
                patch.object(fetch.dukascopy,'fetch',side_effect=RuntimeError('fetch failed')), \
                patch.object(fetch.manager,'fetch') as manager,patch.object(fetch.sys,'argv',['fetch']):
            with self.assertRaisesRegex(RuntimeError,'fetch failed'):fetch.main()
            manager.assert_not_called()

    def test_workflows_fetch_pinned_recipes_before_installation_without_new_token_step(self):
        for name in ('build-suite.yml','diagnose-windows-installation.yml'):
            workflow=(ROOT/'.github/workflows'/name).read_text()
            self.assertIn('python -I tools/fetch_qualification_sources.py',workflow)
            self.assertLess(workflow.index('fetch_qualification_sources.py'),workflow.index('tools/check_installation.py --execute'))


if __name__=='__main__':unittest.main()
