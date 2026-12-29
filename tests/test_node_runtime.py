"""Private, lock-pinned Node.js provisioning without live network access."""
import copy
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('package_suite',ROOT/'tools/package_suite.py')
package=importlib.util.module_from_spec(spec);spec.loader.exec_module(package)
mf=package.mf
node=package.node_runtime


class NodeRuntimeTests(unittest.TestCase):
    def manifest(self):
        return mf.read(ROOT/'suite.json')

    def make_archive(self,folder,platform,*,omit_license=False,link=False,duplicate=False):
        settings=copy.deepcopy(self.manifest()['build']['node_runtime'])
        spec=node.archive_spec(settings,platform)
        archive=folder/spec['archive']
        members={spec['executable_member']:b'fixture node executable',
                 spec['license_member']:b'upstream LICENSE fixture'}
        if omit_license:
            del members[spec['license_member']]
        if platform=='windows':
            with zipfile.ZipFile(archive,'w') as stream:
                for name,data in members.items():
                    info=zipfile.ZipInfo(name)
                    info.create_system=3
                    info.external_attr=((stat.S_IFLNK if link and name==spec['executable_member']
                                         else stat.S_IFREG)|0o644)<<16
                    stream.writestr(info,data)
                if duplicate:
                    # Simulate ambiguous central-directory members without emitting a warning.
                    another=zipfile.ZipInfo(spec['executable_member'])
                    with patch('warnings.warn'):
                        stream.writestr(another,b'duplicate')
                stream.writestr('../outside','never extract this member')
        else:
            with tarfile.open(archive,'w:xz') as stream:
                for name,data in members.items():
                    info=tarfile.TarInfo(name)
                    if link and name==spec['executable_member']:
                        info.type=tarfile.SYMTYPE
                        info.linkname='../outside'
                        stream.addfile(info)
                    else:
                        info.size=len(data)
                        stream.addfile(info,io.BytesIO(data))
                if duplicate:
                    info=tarfile.TarInfo(spec['executable_member'])
                    info.size=1
                    stream.addfile(info,io.BytesIO(b'x'))
                info=tarfile.TarInfo('../outside')
                info.size=1
                stream.addfile(info,io.BytesIO(b'x'))
        settings['sha256'][platform]=node.sha256(archive)
        return settings,archive,spec

    def identity(self,platform,settings):
        return {'version':'v'+settings['version'],'platform':'win32' if platform=='windows' else 'linux','arch':'x64'}

    def test_exact_node_archive_identities_bound_to_suite_lock(self):
        manifest=self.manifest()
        settings=manifest['build']['node_runtime']
        lock=mf.freeze(manifest,'a'*40,lambda *_:'b'*40)
        self.assertEqual(lock['build']['node_runtime'],settings)
        for platform,suffix in [('linux','linux-x64.tar.xz'),('windows','win-x64.zip')]:
            record=node.archive_spec(settings,platform)
            self.assertEqual(record['archive'],f"node-v{settings['version']}-{suffix}")
            self.assertEqual(record['url'],f"https://nodejs.org/dist/v{settings['version']}/{record['archive']}")
            self.assertEqual(record['sha256'],settings['sha256'][platform])
        changed=copy.deepcopy(lock)
        changed['build']['node_runtime']['sha256']['linux']='a'*64
        self.assertNotEqual(mf.digest(lock),mf.digest(changed))

    def test_invalid_runtime_pins_fail_before_downloading(self):
        for mutation in [
            lambda settings:settings.update(version='latest'),
            lambda settings:settings.update(version='24.*'),
            lambda settings:settings.update(version='24.1.0/../'),
            lambda settings:settings['sha256'].pop('windows'),
            lambda settings:settings['sha256'].update(linux='not-a-hash'),
            lambda settings:settings['sha256'].update(macos='a'*64),
            lambda settings:settings.update(url='https://untrusted.invalid'),
        ]:
            manifest=self.manifest()
            mutation(manifest['build']['node_runtime'])
            with self.subTest(settings=manifest['build']['node_runtime']),self.assertRaisesRegex(ValueError,'build.node_runtime'):
                mf.validate(manifest)

    def test_offline_stage_both_platforms_contains_only_private_binary_and_license(self):
        for platform in ('linux','windows'):
            with self.subTest(platform=platform),tempfile.TemporaryDirectory(prefix='Node fixture ü ') as d:
                root=Path(d)
                settings,archive,spec=self.make_archive(root,platform)
                payload=root/'Program Files ü';payload.mkdir()
                identity=self.identity(platform,settings)
                with patch.object(node,'download',side_effect=AssertionError('unexpected network')), \
                        patch.object(node,'probe',return_value=identity) as probe:
                    record=node.stage(settings,payload,platform,archive)
                private=payload/'runtime/node'
                self.assertEqual({p.name for p in private.iterdir()},{spec['executable_name'],'LICENSE','runtime.json'})
                self.assertEqual((private/spec['executable_name']).read_bytes(),b'fixture node executable')
                self.assertEqual((private/'LICENSE').read_bytes(),b'upstream LICENSE fixture')
                self.assertEqual(record,mf.read(private/'runtime.json'))
                self.assertEqual(record['archive_sha256'],node.sha256(archive))
                self.assertEqual(record['identity'],identity)
                self.assertEqual(record['files'],{name:node.sha256(private/name) for name in (spec['executable_name'],'LICENSE')})
                self.assertEqual(probe.call_args.args[0].name,spec['executable_name'])
                self.assertFalse((payload/'bin'/spec['executable_name']).exists())
                self.assertFalse((root/'outside').exists())
                if os.name!='nt':
                    self.assertTrue(os.access(private/spec['executable_name'],os.X_OK))
                with self.assertRaisesRegex(ValueError,'destination already exists'):
                    node.stage(settings,payload,platform,archive)

    def test_checksum_missing_duplicate_or_link_member_never_publishes_runtime(self):
        for platform in ('linux','windows'):
            for failure in ('hash','missing','link','duplicate'):
                with self.subTest(platform=platform,failure=failure),tempfile.TemporaryDirectory() as d:
                    root=Path(d)
                    settings,archive,_=self.make_archive(root,platform,
                        omit_license=failure=='missing',link=failure=='link',duplicate=failure=='duplicate')
                    if failure=='hash':
                        settings['sha256'][platform]='0'*64
                    payload=root/'payload'
                    with patch.object(node,'probe') as probe,self.assertRaisesRegex(ValueError,'SHA-256 mismatch|archive member'):
                        node.stage(settings,payload,platform,archive)
                    probe.assert_not_called()
                    self.assertFalse((payload/'runtime/node').exists())
                    self.assertEqual(list((payload/'runtime').iterdir()),[])

    def test_download_uses_pinned_archive_and_validates_before_probe(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            settings,archive,spec=self.make_archive(root,'linux')
            def download(request,target):
                self.assertEqual(request['url'],spec['url'])
                shutil.copyfile(archive,target)
            with patch.object(node,'download',side_effect=download) as fetch, \
                    patch.object(node,'probe',return_value=self.identity('linux',settings)):
                node.stage(settings,root/'payload','linux')
            fetch.assert_called_once()
            self.assertFalse(fetch.call_args.args[1].exists())

    def test_probe_uses_explicit_binary_and_clean_environment(self):
        platform='windows' if sys.platform=='win32' else 'linux'
        with tempfile.TemporaryDirectory(prefix='Node probe ü ') as d:
            root=Path(d)
            settings=self.manifest()['build']['node_runtime']
            spec=node.archive_spec(settings,platform)
            executable=root/spec['executable_name']
            executable.touch()
            identity=self.identity(platform,settings)
            with patch.dict(os.environ,{'NODE_OPTIONS':'--require foreign.js','NODE_PATH':'foreign','PATH':'developer'}), \
                    patch.object(node.subprocess,'run',return_value=subprocess.CompletedProcess([],0,json.dumps(identity),'')) as call:
                self.assertEqual(node.probe(executable,spec),identity)
                args=call.call_args.args[0]
                self.assertEqual(args[0],str(executable.resolve()))
                self.assertEqual(call.call_args.kwargs['cwd'],executable.parent)
                self.assertTrue(call.call_args.kwargs['check'])
                env=call.call_args.kwargs['env']
                self.assertNotIn('NODE_OPTIONS',env)
                self.assertNotIn('NODE_PATH',env)
                self.assertNotIn('developer',env['PATH'])
                self.assertEqual(os.environ['PATH'],'developer')
                call.return_value.stdout=json.dumps({**identity,'arch':'arm64'})
                with self.assertRaisesRegex(ValueError,'identity mismatch'):
                    node.probe(executable,spec)

    def test_failed_probe_does_not_leave_partial_runtime(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);settings,archive,_=self.make_archive(root,'linux')
            payload=root/'payload'
            with patch.object(node,'probe',side_effect=ValueError('bad identity')),self.assertRaisesRegex(ValueError,'bad identity'):
                node.stage(settings,payload,'linux',archive)
            self.assertEqual(list((payload/'runtime').iterdir()),[])

    def test_packaging_stages_runtime_before_payload_inventory_and_records_identity(self):
        for platform in ('linux','windows'):
            with self.subTest(platform=platform),tempfile.TemporaryDirectory() as d:
                root=Path(d)
                settings,archive,spec=self.make_archive(root,platform)
                manifest=self.manifest()
                manifest['build']['node_runtime']=settings
                manifest['build'].pop("dukascopy_qualification_source", None);manifest['build'].pop("external_runtime_source", None)
                manifest['build'].pop('dukascopy_node',None)
                manifest['build'].pop('workspace_source',None) # historical Node-only installation
                lock=mf.freeze(manifest,'a'*40,lambda *_:'b'*40)
                config={'runtime_layout':mf.MANAGED_LAYOUT,'entry_points':{},'version':lock['version'],
                        'lock_digest':mf.digest(lock),'supported_versions':lock['python']['supported_versions'],'wheels':[]}
                def native_payload(lock,native,payload,platform):
                    (payload/'bin').mkdir(parents=True)
                    (payload/'python').mkdir()
                def builder(lock,payload,output,*args):
                    inventory=mf.read(payload/'installed-payload.json')
                    for name in (spec['executable_name'],'LICENSE','runtime.json'):
                        self.assertEqual(inventory['runtime/node/'+name],node.sha256(payload/'runtime/node'/name))
                    file=output/'dist/installer.fixture'
                    file.write_bytes(b'installer')
                    return file
                with patch.object(package,'native_payload',side_effect=native_payload), \
                        patch.object(package,'stage_sdk'),patch.object(package,'python_payload',return_value=config), \
                        patch.object(package,'build_windows',side_effect=builder),patch.object(package,'build_deb',side_effect=builder), \
                        patch.object(node,'probe',return_value=self.identity(platform,settings)):
                    package.package(lock,root/'native',root/'python',root/'output',platform,node_archive=archive)
                report=mf.read(root/'output/summary.json')
                self.assertEqual(report['node_runtime'],mf.read(root/'output/payload/runtime/node/runtime.json'))

    @unittest.skipUnless(sys.platform=='linux' and shutil.which('dpkg-deb'),'DEB tooling required')
    def test_real_deb_keeps_node_private_and_executable(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);settings,archive,_=self.make_archive(root,'linux')
            manifest=self.manifest();manifest['build']['node_runtime']=settings
            lock=mf.freeze(manifest,'a'*40,lambda *_:'b'*40)
            payload=root/'payload';(payload/'bin').mkdir(parents=True);(payload/'python').mkdir()
            for name in ('mt5sim-gui','mt5sim-cpp','mt5-inference-cli'):
                path=payload/'bin'/name;path.write_text('#!/bin/sh\nexit 0\n');path.chmod(0o755)
            config={'runtime_layout':mf.MANAGED_LAYOUT,'entry_points':{},'version':lock['version'],
                    'lock_digest':mf.digest(lock),'supported_versions':lock['python']['supported_versions']}
            package.launchers(payload,config,'linux')
            with patch.object(node,'probe',return_value=self.identity('linux',settings)):
                node.stage(settings,payload,'linux',archive)
            output=root/'output';(output/'dist').mkdir(parents=True)
            package.build_deb(lock,payload,output,config)
            installed=output/'deb-inspection'
            binary=installed/'usr/lib/marketforge/runtime/node/node'
            self.assertTrue(os.access(binary,os.X_OK))
            self.assertTrue((binary.parent/'LICENSE').is_file())
            self.assertFalse((installed/'usr/bin/node').exists())
            self.assertFalse((installed/'usr/bin/npm').exists())
            self.assertFalse((installed/'usr/bin/npx').exists())

    @unittest.skipUnless(sys.platform=='win32' or shutil.which('makensis') or shutil.which('makensis.exe'),
                         'NSIS compiler required')
    def test_real_nsis_includes_node_in_uninstall_inventory(self):
        with tempfile.TemporaryDirectory(prefix='Node NSIS ü ') as d:
            root=Path(d);settings,archive,_=self.make_archive(root,'windows')
            manifest=self.manifest();manifest['build']['node_runtime']=settings
            lock=mf.freeze(manifest,'a'*40,lambda *_:'b'*40)
            payload=root/'payload';(payload/'bin').mkdir(parents=True);(payload/'python').mkdir()
            for name in ('mt5sim-gui.exe','mt5sim-cpp.exe','mt5-inference-cli.exe'):
                (payload/'bin'/name).write_bytes(b'MZfixture')
            shutil.copy2(ROOT/'packaging/windows/python.ps1',payload/'python/python.ps1')
            config={'runtime_layout':mf.MANAGED_LAYOUT,'entry_points':{},'version':lock['version'],
                    'lock_digest':mf.digest(lock),'supported_versions':lock['python']['supported_versions']}
            mf.write(payload/'python/distribution.json',config)
            package.launchers(payload,config,'windows')
            with patch.object(node,'probe',return_value=self.identity('windows',settings)):
                node.stage(settings,payload,'windows',archive)
            output=root/'output';(output/'dist').mkdir(parents=True)
            installer=package.build_windows(lock,payload,output)
            self.assertEqual(installer.read_bytes()[:2],b'MZ')
            uninstall=(output/'nsis/uninstall-files.nsh').read_text(encoding='utf-8')
            for name in ('node.exe','LICENSE','runtime.json'):
                self.assertIn('Delete "$INSTDIR\\runtime\\node\\'+name+'"',uninstall)
            self.assertIn('RMDir "$INSTDIR\\runtime\\node"',uninstall)
            self.assertFalse((payload/'bin/node.exe').exists())
            self.assertFalse((payload/'bin/npm.cmd').exists())
            self.assertFalse((payload/'bin/npx.cmd').exists())



if __name__=='__main__':unittest.main()
