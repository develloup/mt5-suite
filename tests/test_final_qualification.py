"""Final qualification gates without touching the workstation installation."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]


def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


check=load('final_installation',ROOT/'tools/check_installation.py')
pack=load('final_package',ROOT/'tools/package_suite.py')
mf=check.mf


class FinalQualificationTests(unittest.TestCase):
    def lock(self):
        manifest=mf.read(ROOT/'suite.json')
        manifest['version']='v1.1.0-rc1';manifest['verification']={'upgrade_from':'v1.0.0'}
        manifest['build'].pop('data_manager_qualification_source',None) # historical evidence fixture
        return mf.freeze(manifest,'a'*40,lambda repo,ref:'b'*40)

    def test_exact_installer_and_all_phase_evidence_required(self):
        lock=self.lock()
        for platform in ('linux','windows'):
            with self.subTest(platform=platform),tempfile.TemporaryDirectory() as directory:
                root=Path(directory);name=mf.installer_name(lock['version'],platform)
                file=root/'dist'/name;file.parent.mkdir();file.write_bytes(b'installer fixture')
                report={'success':True,'version':lock['version'],'lock_digest':mf.digest(lock),
                        'installer':name,'sha256':mf.file_sha256(file),'payload_sha256':'c'*64}
                mf.write(root/'summary.json',report)
                _,identity=mf.verify_installer_artifact(lock,root,platform)
                checks=dict.fromkeys(('default_user_root','development_isolation','payload_integrity',
                                      'desktop_gui','inference_selection','upgrade_data_preserved'),True)
                previous=lock['verification']['upgrade_from']
                evidence={'success':True,'platform':'win32' if platform=='windows' else 'linux',
                          'checks':checks,'installer':identity,
                          'payloads':dict.fromkeys(('native_only','fresh','reinstall','upgrade'),'c'*64),
                          'previous_installer':{'file':mf.installer_name(previous,platform),'sha256':'d'*64},
                          'desktop_gui':{'platform':'windows' if platform=='windows' else 'xcb',
                                         'style':'windows11' if platform=='windows' else 'fusion','window':'shown'}}
                if platform=='windows':
                    for key in ('installed_sdk','example_sources','windows_shortcuts','developer_terminal','developer_compiler','custom_data_root','remove_old','example_selection'):
                        checks[key]=True
                    evidence['payloads']['custom_data_root']='c'*64
                    with self.assertRaisesRegex(ValueError,'custom data root'):
                        mf.verify_installation_evidence(lock,evidence,root,platform)
                    evidence['custom_data_root_gui']={**evidence['desktop_gui'],'style':'fusion'}
                    with self.assertRaisesRegex(ValueError,'custom data root'):
                        mf.verify_installation_evidence(lock,evidence,root,platform)
                    evidence['custom_data_root_gui']=dict(evidence['desktop_gui'])
                mf.verify_installation_evidence(lock,evidence,root,platform)
                dm={**evidence,'environment':{'entry_points':['mt5-data-manager']},
                    'checks':dict(checks)}
                with self.assertRaisesRegex(ValueError,'Missing installed Data Manager GUI'):
                    mf.verify_installation_evidence(lock,dm,root,platform)
                dm['checks']['data_manager_gui']=True
                dm['data_manager_gui']={**evidence['desktop_gui'],'inventory':True,'ticks':4,'candles':2,'icon':True,
                                        'decimal_separator':',','json_parquet':True,'ohlc':True,'metadata_preserved':True,
                                        'repeat_sync':True,'native_replay':{'status':'completed','ticks':4,'bars':2}}
                mf.verify_installation_evidence(lock,dm,root,platform)
                dm['data_manager_gui']['native_replay']['bars']=1
                with self.assertRaisesRegex(ValueError,r'Incomplete Python/C\+\+ MarketStore integration'):
                    mf.verify_installation_evidence(lock,dm,root,platform)
                dm['data_manager_gui']['native_replay']['bars']=2
                dm['data_manager_gui']['candles']=0
                with self.assertRaisesRegex(ValueError,'Incomplete installed Data Manager GUI'):
                    mf.verify_installation_evidence(lock,dm,root,platform)
                for key in checks:
                    checks[key]=False
                    with self.assertRaisesRegex(ValueError,'Incomplete final installer'):
                        mf.verify_installation_evidence(lock,evidence,root,platform)
                    checks[key]=True
                evidence['payloads']['reinstall']='e'*64
                with self.assertRaisesRegex(ValueError,'payload qualification mismatch'):
                    mf.verify_installation_evidence(lock,evidence,root,platform)
                evidence['payloads']['reinstall']='c'*64
                evidence['desktop_gui']['platform']='offscreen'
                with self.assertRaisesRegex(ValueError,'desktop platform GUI'):
                    mf.verify_installation_evidence(lock,evidence,root,platform)
                evidence['desktop_gui']['platform']='windows' if platform=='windows' else 'xcb'
                evidence['previous_installer']['sha256']=''
                with self.assertRaisesRegex(ValueError,'previous installer identity'):
                    mf.verify_installation_evidence(lock,evidence,root,platform)
                evidence['previous_installer']['sha256']='d'*64
                file.write_bytes(b'different installer')
                with self.assertRaisesRegex(ValueError,'packaging identity/checksum'):
                    mf.verify_installation_evidence(lock,evidence,root,platform)

    def test_payload_manifest_detects_missing_extra_and_changed_files(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);folder=root/'bin';folder.mkdir()
            binary=folder/'mt5sim-gui';binary.write_bytes(b'native binary')
            manifest=root/'installed-payload.json';mf.write(manifest,mf.payload_inventory(root))
            self.assertEqual(mf.verify_installed_payload(root),mf.file_sha256(manifest))
            binary.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'bin/mt5sim-gui'):mf.verify_installed_payload(root)
            binary.write_bytes(b'native binary')
            extra=folder/'extra.so';extra.write_bytes(b'extra')
            with self.assertRaisesRegex(ValueError,'extra.so'):mf.verify_installed_payload(root)
            extra.unlink()
            binary.unlink()
            with self.assertRaisesRegex(ValueError,'bin/mt5sim-gui'):mf.verify_installed_payload(root)

    @unittest.skipUnless(sys.platform=='linux' and shutil.which('dpkg-deb'),'DEB tooling needed')
    def test_real_deb_extraction_matches_inventory_and_public_links(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);payload=root/'payload';binary=payload/'bin';binary.mkdir(parents=True)
            names=('mt5sim-gui','mt5sim-cpp','mt5-inference-cli','marketforge-python-setup','marketforge-terminal')
            for name in names:
                file=binary/name;file.write_text('#!/bin/sh\nexit 0\n');file.chmod(0o755)
            lock=self.lock();mf.write(payload/'suite.lock.json',lock)
            mf.write(payload/'installed-payload.json',mf.payload_inventory(payload))
            output=root/'package';(output/'dist').mkdir(parents=True)
            file=pack.build_deb(lock,payload,output,{'entry_points':{}})
            extracted=output/'deb-inspection';installed=extracted/'usr/lib/marketforge'
            self.assertEqual(mf.verify_installed_payload(installed),mf.file_sha256(payload/'installed-payload.json'))
            for name in names:
                link=extracted/'usr/bin'/name
                self.assertTrue(link.is_symlink())
                self.assertEqual(link.resolve(),installed/'bin'/name)
            self.assertFalse((extracted/'opt/marketforge').exists())
            self.assertEqual(subprocess.check_output(['dpkg-deb','--field',file,'Version'],text=True).strip(),'1.1.0~rc1')
            depends=subprocess.check_output(['dpkg-deb','--field',file,'Depends'],text=True)
            self.assertNotIn('python3',depends)

    def test_upgrade_uses_new_profile_and_retains_previous_python_state(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);v=check.Verification(self.lock(),root,root)
            first=v.managed_user;first.mkdir()
            file=first/'keep.txt';file.write_bytes(b'fresh install data');v.user_files[file]=file.read_bytes()
            v.upgrade_profile()
            self.assertNotEqual(first,v.managed_user)
            self.assertFalse(v.managed_user.exists())
            config={'version':'v1.0.0','lock_digest':'b'*64}
            old=root/'old';mf.write(old/'python/distribution.json',config)
            key='v1.0.0-'+'b'*16;venv=v.legacy_user/'venvs'/key/'base'
            marker=venv/'marketforge-environment.json';mf.write(marker,config)
            interpreter=venv/('Scripts/python.exe' if v.windows else 'bin/python');interpreter.parent.mkdir();interpreter.write_bytes(b'python fixture')
            pointer=v.legacy_user/'installations'/key/'python-env.txt'
            pointer.parent.mkdir(parents=True);pointer.write_text(str(venv),encoding='utf-8')
            v.preserve_legacy(old,'v1.0.0');v.retained()
            self.assertEqual(v.venvs[0][0],venv)
            pointer.write_text('broken')
            with self.assertRaisesRegex(ValueError,'changed managed user files'):v.retained()

    def test_development_tree_changes_are_not_accepted(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);v=check.Verification(self.lock(),root,root)
            v.development_retained()
            sentinel=next(iter(v.development_files));sentinel.write_text('changed')
            with self.assertRaisesRegex(ValueError,'Development files changed'):v.development_retained()
            sentinel.write_bytes(v.development_files[sentinel])
            (sentinel.parent/'unexpected-directory').mkdir()
            with self.assertRaisesRegex(ValueError,'wrote to development'):v.development_retained()

    def test_desktop_probe_requires_real_platform_not_offscreen(self):
        report='platform=xcb\nstyle=fusion\nwindow=shown'
        self.assertEqual(check.qt.verify_gui_probe(report,False,desktop=True)['platform'],'xcb')
        with self.assertRaises(ValueError):
            check.qt.verify_gui_probe(report.replace('xcb','offscreen'),False,desktop=True)

    def test_build_suite_candidate_recording_is_explicit(self):
        workflow=(ROOT/'.github/workflows/build-suite.yml').read_text()
        self.assertNotIn('record_candidate', workflow)
        self.assertIn('MF_ACCEPTED:', (ROOT/'.github/workflows/approve-rc.yml').read_text())
        self.assertEqual(workflow.split('jobs:',1)[0].count('    secrets:'),1)


if __name__=='__main__':unittest.main()

class WindowsDistributionTests(unittest.TestCase):
    def test_missing_sdk_or_source_is_rejected(self):
        lock=FinalQualificationTests().lock()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'program';user=Path(directory)/'data';sdk=root/'sdk'
            mf.write(sdk/'marketforge-sdk.json',{'version':lock['version'],'lock_digest':mf.digest(lock),
                'platform':'windows','configuration':'Release','families':list(mf.INFERENCE_FAMILIES)})
            mf.write(sdk/'SHA256SUMS.json',{})
            with self.assertRaisesRegex(ValueError,'inventory mismatch'):
                check.verify_windows_distribution(root,user,lock)
            mf.write(sdk/'SHA256SUMS.json',{'marketforge-sdk.json':mf.file_sha256(sdk/'marketforge-sdk.json')})
            with self.assertRaisesRegex(ValueError,'Missing installed SDK export'):
                check.verify_windows_distribution(root,user,lock)

    def test_example_selection_with_mandatory_sdk(self):
        lock=FinalQualificationTests().lock()
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)/'program';user=Path(directory)/'data';sdk=root/'sdk'
            mf.write(sdk/'marketforge-sdk.json',{'version':lock['version'],'lock_digest':mf.digest(lock),
                'platform':'windows','configuration':'Release','families':list(mf.INFERENCE_FAMILIES)})
            for name in ('cmake/MarketForgeSDK.cmake','include/mt5sim/program_api.h',
                         'lib/mt5sim_sdk_network.lib',*(f'inference/{f}/lib/mt5_inference.lib' for f in mf.INFERENCE_FAMILIES)):
                path=sdk/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(b'fixture')
            mf.write(sdk/'SHA256SUMS.json',{p.relative_to(sdk).as_posix():mf.file_sha256(p) for p in sdk.rglob('*') if p.is_file()})
            for name in (*mf.USER_DIRECTORIES,'Dukascopy','HistData','Inferences','Orchestrations','Benchmark',
                         'Logs/Installer','Logs/Simulator','Reports/Backtests','Output/Backtests'):
                (user/name).mkdir(parents=True,exist_ok=True)
            check.verify_windows_distribution(root,user,lock,())
            base=user/'Experts'
            for name in ('CMakeLists.txt','example.cpp','example.dll'):(base/name).write_bytes(b'fixture')
            check.verify_windows_distribution(root,user,lock,('Experts',))
            with self.assertRaisesRegex(ValueError,'Unselected example payload: Experts'):
                check.verify_windows_distribution(root,user,lock,())
            with self.assertRaisesRegex(ValueError,'Missing installed source project: Indicators'):
                check.verify_windows_distribution(root,user,lock,('Experts','Indicators'))
