"""Local release integration: complete fixture bundle and real offline pip install."""
from dsl_release_fixture import write_dsl_zip, write_dsl_attestation
import copy
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import venv
import zipfile

from test_release import baseline,release,notes,mf
from component_metadata_fixture import workspace_loader


def qualify_cell(lock, cell, folder, report):
    contract = mf.component_tests
    expected = contract.expected_reports(lock, cell)
    if not expected:
        return
    folder.mkdir(parents=True, exist_ok=True)
    records = {}
    for component, filename in expected.items():
        path = folder / filename
        path.write_text('<testsuite tests="1" failures="0"><testcase name="fixture"/></testsuite>',
                        encoding='utf-8')
        records[component] = contract.receipt(lock['components'][component], path)
    report['component_tests'] = records
    if cell.startswith('marketforge-cpp-'):
        report['conventions'] = contract.conventions_identity(lock)


def bundle_fixture(root,tooling_commit=None, *, qualified=False):
    _,candidate=baseline()
    if qualified:
        # Exercise the S6 contract separately from the historical RC fixture.
        candidate['build']['workspace_source'] = 'component'
        candidate['build'][mf.component_tests.POLICY_KEY] = mf.component_tests.POLICY
        mf.freeze_workspace(candidate, workspace_loader(mf))
    for packages in candidate['python_dependencies'].values():packages.pop('numpy')
    promoted=release.stable_manifest(candidate,'suite.json',tooling_commit);lock=mf.freeze(promoted,'c'*40,lambda *_:'b'*40)
    bundle=root/'bundle';bundle.mkdir()
    for cell,pins in lock['python_dependencies'].items():
        folder=bundle/cell;report={'success':True,'version':lock['version'],'lock_digest':mf.digest(lock)}
        qualify_cell(lock, cell, folder, report)
        mf.write(folder/'summary.json',report);mf.write(folder/'marketforge-versions.json',report)
        mf.write(folder/'environment.json',{'installed':[{'metadata':{'name':n,'version':v}} for n,v in pins.items()]})
        dist=folder/'dist';dist.mkdir()
        for name in sorted(release.OWN_PYTHON):
            module=name.replace('-','_');metadata=module+'-1.0.0.dist-info'
            files={module+'.py':'VALUE="v1.0.0"\n',metadata+'/METADATA':'Metadata-Version: 2.3\nName: '+name+'\nVersion: 1.0.0\nRequires-Python: >=3.12,<3.15\n',
                   metadata+'/WHEEL':'Wheel-Version: 1.0\nGenerator: Fixture\nRoot-Is-Purelib: true\nTag: py3-none-any\n',
                   metadata+'/licenses/LICENSE':'Example license\nCopyright 2026\n',
                   module+'/config/defaults.jsonnet':'{\n  enabled: true,\n}\n',
                   module+'/scripts/launch.ps1':'Write-Output "example"\n'}
            # Exercise harmless Windows checkout/writer newline differences,
            # including extensionless license files and non-Python text data.
            if lock['build']['windows_runner'] in cell:files={k:v.replace('\n','\r\n') for k,v in files.items()}
            files[metadata+'/RECORD']=''.join(n+',,\n' for n in [*files,metadata+'/RECORD'])
            with zipfile.ZipFile(dist/(module+'-1.0.0-py3-none-any.whl'),'w') as z:
                for path,value in files.items():z.writestr(path,value)
    for runner,platform in [(lock['build']['linux_runner'],'linux'),(lock['build']['windows_runner'],'windows')]:
        for prefix in ('marketforge-cpp-','marketforge-installers-','marketforge-validation-'):
            folder=bundle/(prefix+runner);report={'success':True,'version':lock['version'],'lock_digest':mf.digest(lock)}
            qualify_cell(lock, prefix+runner, folder, report)
            mf.write(folder/'summary.json',report);mf.write(folder/'marketforge-versions.json',report)
            if prefix=='marketforge-validation-':mf.write(folder/'installation.json',{**report,'upgrade_from':None,'checks':{k:True for k in ('fresh_install','native','python','reinstall','uninstall','data_preserved')}})
        native=bundle/('marketforge-cpp-'+runner)
        for kind in (('runtime','sdk','mt5') if platform=='windows' else ('runtime','sdk')):
            (native/f'marketforge-v1.0.0-{kind}-{platform}-x64-lightgbm.zip').write_bytes(b'fixture native archive')
        installer=bundle/('marketforge-installers-'+runner)
        (installer/('marketforge-v1.0.0-windows-x64-setup.exe' if platform=='windows' else 'marketforge-suite_1.0.0_amd64.deb')).write_bytes(b'fixture installer')
    dsl=bundle/'marketforge-dsl';dsl.mkdir()
    dsl_archive=dsl/f"marketforge-{lock['version']}-dsl-configurations.zip"
    write_dsl_zip(dsl_archive)
    write_dsl_attestation(dsl, lock)
    dsl_report={'success':True,'version':lock['version'],'lock_digest':mf.digest(lock)}
    mf.write(dsl/'summary.json',{**dsl_report,'sha256':hashlib.sha256(dsl_archive.read_bytes()).hexdigest(), 'configuration_count':32})
    mf.write(dsl/'marketforge-versions.json',dsl_report)
    mf.write(bundle/'suite.lock.json',lock);mf.write(bundle/'python-dependencies.json',lock['python_dependencies'])
    mf.write(bundle/'summary.json',{'success':True,'version':lock['version'],'lock_digest':mf.digest(lock)})
    mf.write(bundle/'SHA256SUMS.json',{p.relative_to(bundle).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in bundle.rglob('*') if p.is_file()})
    return candidate,lock,bundle


class ReleaseIntegration(unittest.TestCase):
    def test_complete_stable_bundle_and_offline_install_from_local_release_requirements(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);candidate,lock,bundle=bundle_fixture(root)
            release.verify_build(candidate,lock,bundle)
            assets=release.stage_assets(lock,bundle,root/'assets')
            self.assertTrue((assets/f"marketforge-{lock['version']}-dsl-build-attestation.json").is_file())
            self.assertTrue((assets/f"marketforge-{lock['version']}-dsl-python-runtime.json").is_file())
            notes.python_assets('test/suite',lock,bundle,assets,lambda names:{} if not names else self.fail('No external fixture dependencies'))
            self.assertEqual(len(list(assets.glob('*.whl'))),5)
            remote=(assets/'marketforge-python-base.txt').read_text()
            self.assertIn('https://github.com/test/suite/releases/download/v1.0.0/',remote)
            self.assertIn('#sha256=',remote)
            venv.EnvBuilder(with_pip=True).create(root/'.venv')
            python=root/'.venv'/('Scripts/python.exe' if os.name=='nt' else 'bin/python')
            subprocess.run([str(python),'-X','utf8','-I','-m','pip','--isolated','--disable-pip-version-check','install',
                            '--no-index','-r','marketforge-python-base-local.txt'],cwd=assets,check=True,stdout=subprocess.DEVNULL)
            subprocess.run([str(python),'-I','-c','import importlib.metadata as m; assert all(m.version(n)=="1.0.0" for n in ["mt5-trading-common","mt5-trading-models","mt5-trading-pipeline","mt5-trading-research","mt5-trading-orchestrator"])'],check=True)

    def test_modified_bundle_or_dependency_drift_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);candidate,lock,bundle=bundle_fixture(root)
            file=next(bundle.rglob('*.zip'));file.write_bytes(b'changed after checksum')
            with self.assertRaisesRegex(ValueError,'checksum mismatch'):release.verify_build(candidate,lock,bundle)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);candidate,lock,bundle=bundle_fixture(root)
            pins=mf.read(bundle/'python-dependencies.json');next(iter(pins.values()))['unvalidated-package']='9.0'
            mf.write(bundle/'python-dependencies.json',pins)
            hashes=mf.read(bundle/'SHA256SUMS.json');hashes['python-dependencies.json']=hashlib.sha256((bundle/'python-dependencies.json').read_bytes()).hexdigest();mf.write(bundle/'SHA256SUMS.json',hashes)
            with self.assertRaisesRegex(ValueError,'dependency versions'):release.verify_build(candidate,lock,bundle)

    def test_stable_bundle_uses_new_tooling_without_a_new_candidate(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);candidate,lock,bundle=bundle_fixture(root,tooling_commit='f'*40)
            release.verify_build(candidate,lock,bundle)
            self.assertEqual(lock['promotion']['source_suite_commit'],candidate['suite_commit'])
            self.assertEqual(lock['promotion']['tooling_commit'],'f'*40)
            self.assertEqual(lock['components'],candidate['components'])
            self.assertEqual(candidate['version'],'v1.0.0-rc6')
            assets=release.stage_assets(lock,bundle,root/'assets')
            notes.python_assets('test/suite',lock,bundle,assets,lambda names:{})
            self.assertEqual(len(list(assets.glob('*.whl'))),len(release.OWN_PYTHON))

    def test_missing_platform_sdk_or_substantive_wheel_difference_fails(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);candidate,lock,bundle=bundle_fixture(root)
            next(bundle.rglob('*-sdk-windows-x64-lightgbm.zip')).unlink()
            with self.assertRaisesRegex(ValueError,'native release archive'):release.stage_assets(lock,bundle,root/'assets')
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);candidate,lock,bundle=bundle_fixture(root);assets=root/'assets';assets.mkdir()
            wheel=next((bundle/('marketforge-python-'+lock['build']['windows_runner']+'-3.12-base')).rglob('*.whl'))
            with zipfile.ZipFile(wheel) as archive:files={n:archive.read(n) for n in archive.namelist()}
            code=next(n for n in files if n.endswith('.py'));files[code]=b'different_code=True\n'
            with zipfile.ZipFile(wheel,'w') as archive:
                for name,value in files.items():archive.writestr(name,value)
            with self.assertRaisesRegex(ValueError,'package content differs') as error:
                notes.python_assets('test/suite',lock,bundle,assets,lambda _: {})
            self.assertIn(wheel.name,str(error.exception))
            self.assertIn(code,str(error.exception))
            self.assertIn('sha256=',str(error.exception))


if __name__=='__main__':unittest.main()
