"""Private downloader packaging contracts; no registry access in preflight."""
import base64
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile
from component_metadata_fixture import TEST_VERSION, freeze_with_runtime

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('package_suite',ROOT/'tools/package_suite.py')
package=importlib.util.module_from_spec(spec);spec.loader.exec_module(package)
duka=package.dukascopy_runtime;node=package.node_runtime;mf=package.mf
bootstrap_spec=importlib.util.spec_from_file_location('bootstrap',ROOT/'packaging/python/setup.py')
bootstrap=importlib.util.module_from_spec(bootstrap_spec);bootstrap_spec.loader.exec_module(bootstrap)


def fixture_lock(version=TEST_VERSION):
    return {'lockfileVersion':3,'packages':{'':{'dependencies':{'dukascopy-node':version}},
            'node_modules/dukascopy-node':{'version':version,'resolved':duka.REGISTRY+'dukascopy-node/-/dukascopy-node-'+version+'.tgz',
                                           'integrity':'sha512-'+base64.b64encode(b'a'*64).decode()}}}


class DukascopyRuntimeTests(unittest.TestCase):
    def archive(self,root,platform):
        settings=mf.read(ROOT/'suite.json')['build']['node_runtime']
        spec=node.archive_spec(settings,platform)
        top=spec['executable_member'].split('/')[0]
        npm=top+('/node_modules/npm/' if platform=='windows' else '/lib/node_modules/npm/')
        members={spec['executable_member']:b'node',spec['license_member']:b'license',
                 npm+'bin/npm-cli.js':b'fixture npm',npm+'package.json':b'{}',top+'/unrelated':b'not npm'}
        archive=root/spec['archive']
        if platform=='windows':
            with zipfile.ZipFile(archive,'w') as stream:
                for path,data in members.items():stream.writestr(path,data)
        else:
            with tarfile.open(archive,'w:xz') as stream:
                for path,data in members.items():
                    info=tarfile.TarInfo(path);info.size=len(data);stream.addfile(info,io.BytesIO(data))
        spec['sha256']=node.sha256(archive)
        settings['sha256'][platform]=spec['sha256']
        return archive,spec,settings

    def fake_npm(self,executable,npm,project,build,args):
        self.assertTrue(executable.is_file());self.assertTrue(npm.is_file())
        self.assertEqual(mf.read(project/'package.json')['dependencies'],{'dukascopy-node':TEST_VERSION})
        if args[0]=='install':
            mf.write(project/'package-lock.json',fixture_lock())
        elif args==['ci']:
            self.assertEqual(mf.read(project/'package-lock.json'),fixture_lock())
            module=project/'node_modules/dukascopy-node'
            cli=module/'dist/cli/index.js';cli.parent.mkdir(parents=True)
            cli.write_text('// fixture',encoding='utf-8')
            mf.write(module/'package.json',{'name':'dukascopy-node','version':TEST_VERSION,'bin':{'dukascopy-node':'./dist/cli/index.js'},'license':'MIT'})
            (module/'LICENSE').write_text('fixture license',encoding='utf-8')
        else:self.fail('Unexpected npm operation')

    def test_stage_both_platforms_and_never_ship_npm(self):
        for platform in ('linux','windows'):
            for supplied in (False,True):
                with self.subTest(platform=platform,supplied=supplied),tempfile.TemporaryDirectory(prefix='Duka ü ') as d:
                    root=Path(d);archive,spec,settings=self.archive(root,platform)
                    payload=root/'payload'
                    with patch.object(node,'probe',return_value={}):
                        node.stage(settings,payload,platform,archive)
                    package_lock=duka.make_record(fixture_lock(),TEST_VERSION) if supplied else None
                    if not supplied:
                        with self.assertRaisesRegex(ValueError,'frozen Dukascopy'):
                            duka.stage(TEST_VERSION,payload,archive,spec,node,package_lock=None)
                        continue
                    with patch.object(duka,'run_npm',side_effect=self.fake_npm) as npm, \
                            patch.object(duka.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'--instrument --date-from','')) as run:
                        record=duka.stage(TEST_VERSION,payload,archive,spec,node,package_lock=package_lock)
                    self.assertEqual([x.args[-1][0] for x in npm.call_args_list],['ci'])
                    executable=Path(run.call_args.args[0][0])
                    self.assertTrue(executable.is_absolute())
                    self.assertEqual(executable.resolve(strict=True),
                                     (payload/'runtime/node'/spec['executable_name']).resolve(strict=True))
                    private=payload/'runtime/dukascopy'
                    self.assertEqual(record,mf.read(private/'runtime.json'))
                    self.assertEqual(record['package_lock_sha256'],node.sha256(private/'package-lock.json'))
                    self.assertTrue((private/record['entry']).is_file())
                    self.assertFalse(any(path.name=='npm-cli.js' for path in payload.rglob('*')))

    def test_package_uses_one_archive_and_retains_lock_report(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);archive,spec,settings=self.archive(root,'linux')
            manifest=mf.read(ROOT/'suite.json');manifest['build']['node_runtime']=settings
            lock=freeze_with_runtime(mf, manifest,'a'*40,lambda *_:'b'*40)
            lock['dukascopy_lock']=duka.make_record(fixture_lock(),TEST_VERSION)
            config={'runtime_layout':mf.MANAGED_LAYOUT,'entry_points':{},'version':lock['version'],
                    'lock_digest':mf.digest(lock),'supported_versions':lock['python']['supported_versions'],
                    'dukascopy_node':TEST_VERSION,'wheels':[]}
            def native_payload(lock,native,payload,platform):
                (payload/'bin').mkdir(parents=True)
                (payload/'python').mkdir()
            def download(request,target):
                import shutil
                shutil.copyfile(archive,target)
            def builder(lock,payload,output,config):
                files=mf.read(payload/'installed-payload.json')
                for item in ('runtime/node/node','runtime/dukascopy/package.json',
                             'runtime/dukascopy/package-lock.json','runtime/dukascopy/node_modules/dukascopy-node/dist/cli/index.js',
                             'runtime/dukascopy/runtime.json'):
                    self.assertIn(item,files)
                result=output/'dist'/mf.installer_name(lock['version'],'linux');result.write_bytes(b'installer');return result
            with patch.object(package,'native_payload',side_effect=native_payload), \
                    patch.object(package,'stage_sdk'),patch.object(package,'python_payload',return_value=config), \
                    patch.object(package,'build_deb',side_effect=builder),patch.object(node,'download',side_effect=download) as fetch, \
                    patch.object(node,'probe',return_value={}),patch.object(duka,'run_npm',side_effect=self.fake_npm), \
                    patch.object(duka.subprocess,'run',return_value=subprocess.CompletedProcess([],0,'--instrument --date-from','')):
                package.package(lock,root/'native',root/'python',root/'output','linux')
            fetch.assert_called_once()
            report=mf.read(root/'output/summary.json')
            self.assertEqual(report['dukascopy_runtime']['package'],f'dukascopy-node@{TEST_VERSION}')
            self.assertEqual(report['dukascopy_runtime']['package_lock_sha256'],
                             node.sha256(root/'output/dukascopy-package-lock.json'))
            # Publication consumes only reports and installer, not the staging tree.
            import shutil
            shutil.rmtree(root/'output/payload')
            (root/'output/marketforge-versions.json').unlink()
            mf.verify_installer_artifact(lock,root/'output','linux')
            (root/'output/dukascopy-licenses.json').write_text('{}')
            with self.assertRaisesRegex(ValueError,'evidence mismatch'):
                mf.verify_installer_artifact(lock,root/'output','linux')

    def test_controller_freezes_once_and_reuses_exact_record(self):
        manifest=mf.read(ROOT/'suite.json')
        lock=freeze_with_runtime(mf, manifest,'a'*40,lambda *_:'b'*40)
        frozen=duka.make_record(fixture_lock(),TEST_VERSION)
        with patch.object(duka,'resolve_lock',return_value=frozen) as resolver:
            mf.freeze_dukascopy(lock,resolver=resolver)
            mf.freeze_dukascopy(lock,resolver=resolver)
            resolver.assert_called_once()
        other=freeze_with_runtime(mf, manifest,'c'*40,lambda *_:'b'*40)
        mf.freeze_dukascopy(other,reuse=lambda _:frozen,resolver=lambda *a:self.fail('Unexpected resolution'))
        self.assertEqual(other['dukascopy_lock'],lock['dukascopy_lock'])
        other['dukascopy_lock']=dict(frozen,package_lock_sha256='0'*64)
        with self.assertRaisesRegex(ValueError,'checksum'):
            mf.validate(other,locked=True)

    def test_component_update_changes_frozen_graph_without_suite_manifest_edit(self):
        manifest = mf.read(ROOT/'suite.json')
        versions = (TEST_VERSION, '9.0.1')
        locks = []
        for commit, version in zip(('b'*40, 'c'*40), versions):
            with self.subTest(version=version):
                lock = freeze_with_runtime(mf, manifest, 'a'*40, lambda *_: commit, version)
                def resolve(requested, settings, node_module):
                    self.assertEqual(requested, version)
                    self.assertEqual(settings, manifest['build']['node_runtime'])
                    return duka.make_record(fixture_lock(requested), requested)
                mf.freeze_dukascopy(lock, resolver=resolve)
                self.assertEqual(lock['build']['dukascopy_node'], version)
                self.assertEqual(lock['dukascopy_lock']['package'], 'dukascopy-node@'+version)
                locks.append(lock)
        self.assertNotIn('dukascopy_node', manifest['build'])
        self.assertNotEqual(locks[0]['dukascopy_lock']['package_lock_sha256'],
                            locks[1]['dukascopy_lock']['package_lock_sha256'])
        self.assertNotEqual(locks[0]['components']['common_py']['python_metadata']['sha256'],
                            locks[1]['components']['common_py']['python_metadata']['sha256'])
        locks[1]['dukascopy_lock'] = locks[0]['dukascopy_lock']
        with self.assertRaises(ValueError):
            mf.validate(locks[1], locked=True)

    def test_reuse_verified_earlier_rc_and_reject_corruption(self):
        manifest=mf.read(ROOT/'suite.json');manifest['version']='v1.1.0-rc51'
        current=freeze_with_runtime(mf, manifest,'a'*40,lambda *_:'b'*40)
        manifest['version']='v1.1.0-rc50'
        previous=freeze_with_runtime(mf, manifest,'c'*40,lambda *_:'b'*40)
        previous['dukascopy_lock']=duka.make_record(fixture_lock(),TEST_VERSION)
        transport=mf.load_tool('artifact_store')
        store=transport.ReleaseArtifactStore('test/suite',42,previous['version'],previous['suite_commit'])
        release={'id':42,'tag_name':previous['version'],'target_commitish':previous['suite_commit'],
                 'body':store.marker,'prerelease':True,'draft':True}
        from unittest.mock import Mock
        api=Mock()
        content=duka.canonical_bytes(previous)
        import hashlib
        asset={'name':'marketforge-suite-lock.json','id':123,'size':len(content),
               'digest':'sha256:'+hashlib.sha256(content).hexdigest(),'state':'uploaded'}
        api.request.side_effect=lambda endpoint: [asset] if '/assets?' in endpoint else release
        api.download.side_effect=lambda repository,asset_id,path:path.write_bytes(content)
        transport.GitHubTransport=lambda:api
        with patch.object(mf,'load_tool',side_effect=lambda name:transport if name=='artifact_store' else duka):
            record=mf.earlier_dukascopy_record(current,'test/suite',42)
            self.assertEqual(record,previous['dukascopy_lock'])
            updated_manifest = mf.read(ROOT/'suite.json');updated_manifest['version'] = current['version']
            updated = freeze_with_runtime(mf, updated_manifest, 'a'*40, lambda *_:'d'*40, '9.0.1')
            self.assertIsNone(mf.earlier_dukascopy_record(updated,'test/suite',42))
            current['build']['node_runtime']['sha256']['linux']='4'*64
            self.assertIsNone(mf.earlier_dukascopy_record(current,'test/suite',42))
            api.download.side_effect=lambda repository,asset_id,path:path.write_bytes(b'wrong')
            with self.assertRaisesRegex(ValueError,'integrity'):
                mf.earlier_dukascopy_record(current,'test/suite',42)
            current['version']=previous['version']
            with self.assertRaisesRegex(ValueError,'earlier RC'):
                mf.earlier_dukascopy_record(current,'test/suite',42)

    def test_stable_promotion_keeps_entire_graph(self):
        release=mf.load_tool('release_suite')
        manifest=mf.read(ROOT/'suite.json');manifest.pop('inference_backends',None)
        candidate=freeze_with_runtime(mf, manifest,'a'*40,lambda *_:'b'*40)
        candidate['dukascopy_lock']=duka.make_record(fixture_lock(),TEST_VERSION)
        version=mf.versions(candidate['version'])['python']
        candidate['python_dependencies']={cell:{name:version for name in release.OWN_PYTHON}
                                         for cell in release.expected_cells(candidate)}
        release.verify_rc_configuration(manifest, manifest, candidate)
        promoted=release.stable_manifest(candidate,'suite.json')
        stable=mf.freeze(promoted,'c'*40,lambda *_:'b'*40)
        mf.freeze_dukascopy(stable,resolver=lambda *a:self.fail('Unexpected resolution'))
        self.assertEqual(stable['dukascopy_lock'],candidate['dukascopy_lock'])
        stable.pop('dukascopy_lock')
        with self.assertRaisesRegex(ValueError,'Stable promotion'):
            mf.freeze_dukascopy(stable)

    def test_controller_resolves_with_pinned_npm_only(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);archive,spec,settings=self.archive(root,'linux')
            import shutil
            with patch.object(node,'download',side_effect=lambda spec,target:shutil.copyfile(archive,target)), \
                    patch.object(node,'probe',return_value={}),patch.object(duka,'run_npm',side_effect=self.fake_npm) as npm:
                actual=duka.resolve_lock(TEST_VERSION,settings,node)
            self.assertEqual(actual,duka.make_record(fixture_lock(),TEST_VERSION))
            self.assertEqual([x.args[-1] for x in npm.call_args_list],[['install','--package-lock-only','--lockfile-version=3']])

    def test_lock_rejects_foreign_or_unpinned_dependency(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'lock.json'
            for change in ({'version':'9.9.9'},{'resolved':'https://foreign.invalid/pkg.tgz'},
                           {'integrity':None},{'link':True}):
                lock=fixture_lock();lock['packages']['node_modules/dukascopy-node'].update(change)
                mf.write(path,lock)
                with self.assertRaises(ValueError):duka.verify_lock(path,TEST_VERSION)

    def test_npm_is_explicit_script_disabled_and_no_global_config(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);executable=root/'node';npm=root/'npm-cli.js'
            with patch.dict(os.environ,{'NODE_OPTIONS':'foreign','npm_config_userconfig':'foreign'}), \
                    patch.object(duka.subprocess,'run') as run:
                duka.run_npm(executable,npm,root,root,['ci'])
                args=run.call_args.args[0];kwargs=run.call_args.kwargs
                self.assertEqual(args[:3],[str(executable),str(npm),'ci'])
                for flag in ('--ignore-scripts','--no-audit','--no-fund','--omit=dev','--bin-links=false'):
                    self.assertIn(flag,args)
                self.assertNotIn('NODE_OPTIONS',kwargs['env'])
                self.assertNotIn('npm_config_userconfig',kwargs['env'])

    def test_managed_launcher_root_is_not_data_root_or_inherited_override(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'installed ü';(root/'python').mkdir(parents=True)
            config={'runtime_layout':mf.MANAGED_LAYOUT,'dukascopy_node':TEST_VERSION,
                    'version':'v1.1.0-rc26','lock_digest':'b'*64,'supported_versions':['3.12'],
                    'entry_points':{'mt5-test':'fixture'}}
            with patch.dict(os.environ,{'MARKETFORGE_INSTALL_ROOT':'foreign','MARKETFORGE_HOME':str(Path(d)/'data')}):
                env=bootstrap.launch_environment(root,config)
                self.assertEqual(env['MARKETFORGE_INSTALL_ROOT'],str(root.resolve()))
                self.assertNotEqual(env['MARKETFORGE_INSTALL_ROOT'],env['MT5_ROOT'])
                self.assertEqual(os.environ['MARKETFORGE_INSTALL_ROOT'],'foreign')
            package.launchers(root,config,'windows')
            wrapper=(root/'bin/mt5-test.cmd').read_text()
            self.assertIn('"%~dp0mt5-test.exe" %*',wrapper)
            self.assertNotIn('MARKETFORGE_INSTALL_ROOT',wrapper)

    def test_old_lock_without_private_downloader_remains_supported(self):
        value=mf.read(ROOT/'suite.json');value['build'].pop("dukascopy_qualification_source", None);value['build'].pop("external_runtime_source", None)
        mf.validate(value)
        value['build']['dukascopy_node']=TEST_VERSION
        historical=mf.freeze(value,'a'*40,lambda *_:'b'*40)
        historical['dukascopy_lock']=duka.make_record(fixture_lock(),TEST_VERSION)
        mf.validate(historical,locked=True)
        self.assertEqual(mf.dukascopy_record(historical,required=True),historical['dukascopy_lock'])
        value['build']['dukascopy_node']='latest'
        with self.assertRaisesRegex(ValueError,'build.dukascopy_node'):mf.validate(value)


if __name__=='__main__':unittest.main()
