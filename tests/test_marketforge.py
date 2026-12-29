from dsl_release_fixture import write_dsl_zip, write_dsl_attestation
import copy
import ctypes
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

ROOT = Path(__file__).parents[1]
def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'tools'/(name+'.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
mf=load('marketforge'); versioning=load('marketforge_versioning')


def git(directory,*args):
    return subprocess.check_output(['git','-C',str(directory),*args],text=True).strip()


def commit(directory):
    git(directory,'init','-q');git(directory,'add','.')
    git(directory,'-c','user.name=Test','-c','user.email=test@example.invalid','commit','-qm','fixture')
    return git(directory,'rev-parse','HEAD')


class MarketForgeTests(unittest.TestCase):
    def manifest(self):
        # This is a fixed RC fixture, independent of the version being released.
        value=json.loads((ROOT/'suite.json').read_text());value['version']='v1.0.0-rc1'
        value['components'].pop('indicator_cpp',None);value.pop('promotion',None);value.pop('python_dependencies',None);value['verification']={'upgrade_from':None};value.pop('inference_backends',None);value.pop('runtime_layout',None);value["build"].pop("dukascopy_qualification_source", None);value["build"].pop("external_runtime_source", None);value["build"].pop("component_test_policy", None)
        value['python'].pop('profile_source', None)
        value['build'].update(linux_runner='ubuntu-24.04',windows_runner='windows-2022')
        value['python']['supported_versions']=['3.12','3.13','3.14'];value['build']['tool_python']='3.14'
        for entry in value['components'].values():entry.pop('commit',None);entry['ref']='main'
        return value
    def lock(self): return mf.freeze(self.manifest(),'a'*40,lambda repo,ref:'b'*40)

    def test_manifest_freezes_every_source_once_and_retains_version_string(self):
        calls=[]
        value=mf.freeze(self.manifest(),'a'*40,lambda repo,ref:(calls.append((repo,ref)) or 'b'*40))
        self.assertEqual(len(calls),11);self.assertEqual(value['version'],'v1.0.0-rc1')
        self.assertTrue(all('ref' not in x and x['commit']=='b'*40 for x in value['components'].values()))
        self.assertEqual(mf.versions(value['version'])['python'],'1.0.0rc1')
        self.assertEqual(mf.versions('v1.0.0')['display'],'v1.0.0')

    def test_invalid_baselines_fail_before_network_or_build(self):
        for mutate in [lambda v:v.update(version='1.0'),lambda v:v['components']['common_py'].update(path='../escape'),
                       lambda v:v['components']['ea_cpp'].update(commit='main'),lambda v:v['python'].update(supported_versions=['3.12','3.14']),
                       lambda v:v['build'].update(linux_runner='ubuntu-latest')]:
            value=self.manifest();mutate(value)
            with self.assertRaises(ValueError):mf.validate(value)
        with self.assertRaises(ValueError):mf.validate(self.manifest(),locked=True)

    def test_matrix_and_locked_dependencies_survive_render(self):
        lock=self.lock()
        lock['python_dependencies']={'marketforge-python-ubuntu-24.04-3.12-base':{'numpy':'2.0.0'}}
        with tempfile.TemporaryDirectory() as d:
            mf.render(lock,Path(d))
            python=mf.read(Path(d)/'python.json')
            self.assertEqual(python['dependency_locks'],lock['python_dependencies'])
            self.assertEqual(len(json.loads(mf.outputs(lock)['python_matrix'])['python']),3)
            self.assertEqual(mf.cpp_config(lock)['sources']['common']['ref'],'b'*40)

    def test_source_preparation_pins_internal_prereleases_and_restores_sdist_paths(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);lock=self.lock()
            for key,entry in lock['components'].items():
                source=root/entry['path'];source.mkdir(parents=True)
                if entry['kind']=='python':
                    name='mt5-'+key.replace('_','-')
                    (source/'pyproject.toml').write_text('[build-system]\nrequires=["hatchling"]\nbuild-backend="hatchling.build"\n[project]\nname="'+name+'"\nversion="0.1.0"\nrequires-python=">=3.12"\ndependencies=["mt5-common-py>=0.1"]\n[project.scripts]\nprobe="app:main"\n')
                    (source/'app.py').write_text('def main():return 0\n')
                else:(source/'CMakeLists.txt').write_text('cmake_minimum_required(VERSION 3.28)\n')
                entry['commit']=commit(source)
            versioning.prepare(lock,root)
            source=root/lock['components']['pipeline_py']['path']
            metadata=tomllib.loads((source/'pyproject.toml').read_text())
            self.assertEqual(metadata['project']['version'],'1.0.0rc1')
            self.assertEqual(metadata['project']['dependencies'],['mt5-common-py==1.0.0rc1'])
            self.assertEqual(metadata['project']['requires-python'],'>=3.12')
            self.assertTrue(metadata['project']['scripts']['probe'].startswith('_marketforge_'))
            versioning.prepare(lock,root)  # Same baseline is idempotent.
            other=copy.deepcopy(lock);other['version']='v1.0.0-rc2'
            with self.assertRaisesRegex(ValueError,'fresh checkouts'):versioning.prepare(other,root)

    def test_collection_refuses_missing_or_mixed_version_cells(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);artifacts=root/'artifacts';artifacts.mkdir()
            lock=self.lock()
            with self.assertRaisesRegex(ValueError,'Missing/failed'):mf.collect(lock,artifacts,root/'output')
            self.assertFalse((root/'output').exists())

    def test_collection_requires_one_baseline_for_all_18_cells(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);artifacts=root/'artifacts';lock=self.lock()
            names=['marketforge-cpp-'+os_name for os_name in ('ubuntu-24.04','windows-2022')]
            names += ['marketforge-python-'+os_name+'-'+py+'-'+profile
                      for os_name in ('ubuntu-24.04','windows-2022')
                      for py in lock['python']['supported_versions'] for profile in ('base','full')]
            names += ['marketforge-dsl']
            names += [prefix+os_name for prefix in ('marketforge-installers-','marketforge-validation-') for os_name in ('ubuntu-24.04','windows-2022')]
            report={'version':lock['version'],'lock_digest':mf.digest(lock)}
            for name in names:
                folder=artifacts/name
                mf.write(folder/'summary.json',{'success':True})
                mf.write(folder/'marketforge-versions.json',report)
                if name == 'marketforge-dsl':
                    import hashlib
                    archive=folder/f"marketforge-{lock['version']}-dsl-configurations.zip"
                    write_dsl_zip(archive)
                    write_dsl_attestation(folder, lock)
                    mf.write(folder/'summary.json',{**report, 'success': True, 'sha256':hashlib.sha256(archive.read_bytes()).hexdigest(), 'configuration_count':32})
                if name.startswith('marketforge-validation-'):
                    mf.write(folder/'installation.json',{'version':lock['version'],'lock_digest':mf.digest(lock),'upgrade_from':None,'checks':{k:True for k in ('fresh_install','native','python','reinstall','uninstall','data_preserved')}})
                if name.startswith('marketforge-python'):
                    mf.write(folder/'environment.json',{'installed':[{'metadata':{'name':'pip','version':'25.0'}},
                                                               {'metadata':{'name':'numpy','version':'2.0'}}]})
            wrong=artifacts/names[-1]/'marketforge-versions.json'
            mf.write(wrong,{**report,'lock_digest':'wrong'})
            with self.assertRaisesRegex(ValueError,'Wrong version/baseline'):mf.collect(lock,artifacts,root/'rejected')
            self.assertFalse((root/'rejected').exists())
            mf.write(wrong,report);mf.collect(lock,artifacts,root/'complete')
            self.assertEqual(len(mf.read(root/'complete/summary.json')['cells']),19)
            self.assertEqual(len(mf.read(root/'complete/python-dependencies.json')),12)
            self.assertEqual(next(iter(mf.read(root/'complete/python-dependencies.json').values())),{'numpy':'2.0'})
            self.assertIn('suite.lock.json',mf.read(root/'complete/SHA256SUMS.json'))
            mf.collect(lock, artifacts, root/'compact', copy_cells=False)
            self.assertEqual(mf.read(root/'compact/summary.json'), mf.read(root/'complete/summary.json'))
            self.assertEqual(mf.read(root/'compact/python-dependencies.json'), mf.read(root/'complete/python-dependencies.json'))
            self.assertFalse((root/'compact'/names[0]).exists())
            self.assertIn('suite.lock.json', mf.read(root/'compact/SHA256SUMS.json'))


    def test_no_automatic_runner_expense_and_reusable_children(self):
        workflows=ROOT/'.github/workflows'
        self.assertFalse((workflows/'cpp-build.yml').exists())
        for name in ['build-python.yml','build-cpp.yml','build-suite.yml']:
            text=(workflows/name).read_text()
            self.assertIn('workflow_call:',text)
            dispatch = (workflows/'build-cpp-standalone.yml').read_text() if name == 'build-cpp.yml' else text
            self.assertIn('workflow_dispatch:',dispatch)
            self.assertNotIn('\n  push:',text);self.assertNotIn('\n  pull_request:',text)
            self.assertNotIn('common_ref:',text)
        self.assertIn('marketforge-candidates',(ROOT/'tools/marketforge.py').read_text())

    @unittest.skipUnless(os.name != 'nt' and shutil.which('cmake') and shutil.which('c++'),'Local Linux native contract; Windows covered by native build job')
    def test_real_native_binary_versions_and_normal_main_forwarding(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/'source';source.mkdir();build=root/'build'
            (source/'CMakeLists.txt').write_text('cmake_minimum_required(VERSION 3.28)\nproject(Fixture VERSION 0.1.0 LANGUAGES CXX)\nadd_library(mt5_trading_common SHARED library.cpp)\nadd_executable(mt5sim-cpp main.cpp)\nfile(WRITE "${CMAKE_BINARY_DIR}/native-version.txt" "${PROJECT_VERSION}")\n')
            with (source/'CMakeLists.txt').open('a') as stream:
                stream.write('target_compile_definitions(mt5_trading_common PUBLIC MT5SIM_VERSION=\"0.1.0\")\n'
                             'add_executable(mt5sim-gui gui.cpp)\n'
                             'target_link_libraries(mt5sim-gui PRIVATE mt5_trading_common)\n'
                             'set_target_properties(mt5sim-gui PROPERTIES MARKETFORGE_OWNS_VERSION_COMMAND TRUE)\n')
            (source/'gui.cpp').write_text('#include <iostream>\nint main(){std::cout << MT5SIM_VERSION << "\\n";}\n')
            (source/'library.cpp').write_text('int untouched(){return 42;}\n')
            (source/'main.cpp').write_text('#include <iostream>\nint main(int argc,char** argv){std::cout<<"normal:"<<argc<<"\\n";return 7;}\n')
            info={'version':'v1.0.0-rc1','component':'common_cpp','commit':'b'*40};mf.write(source/'build-info.json',info)
            subprocess.run(['cmake','-S',str(source),'-B',str(build),'-DCMAKE_BUILD_TYPE=Release','-DCMAKE_PROJECT_INCLUDE='+str(ROOT/'tools/cmake/MarketForgeVersion.cmake'),'-DMARKETFORGE_BUILD_INFO='+str(source/'build-info.json')],check=True,stdout=subprocess.DEVNULL)
            subprocess.run(['cmake','--build',str(build),'--parallel','2'],check=True,stdout=subprocess.DEVNULL)
            suffix='.exe' if os.name=='nt' else ''
            executable=build/('mt5sim-cpp'+suffix)
            self.assertEqual(subprocess.check_output([str(executable),'--version'],text=True).strip(),'v1.0.0-rc1')
            result=subprocess.run([str(executable),'--help'],capture_output=True,text=True)
            self.assertEqual(result.returncode,7);self.assertEqual(result.stdout.strip(),'normal:2')
            library=next(build.glob('**/mt5_trading_common.dll')) if os.name=='nt' else next(build.glob('libmt5_trading_common.so'))
            dll=ctypes.CDLL(str(library));dll.marketforge_build_info.restype=ctypes.c_char_p
            self.assertEqual(json.loads(dll.marketforge_build_info()),info)
            self.assertEqual((build/'native-version.txt').read_text(),'0.1.0')
            self.assertEqual(subprocess.check_output([str(build/('mt5sim-gui'+suffix)),'--version'],text=True).strip(),'v1.0.0-rc1')


if __name__=='__main__':unittest.main()
