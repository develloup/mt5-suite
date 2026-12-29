"""Full Python package coverage across checkout, versioning and installation."""
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import tomllib
import unittest
import zipfile

ROOT=Path(__file__).resolve().parents[1]

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module

mf=load('marketforge',ROOT/'tools/marketforge.py')
versioning=load('marketforge_versioning',ROOT/'tools/marketforge_versioning.py')
bootstrap=load('bootstrap',ROOT/'packaging/python/setup.py')

class SuitePackagesTests(unittest.TestCase):
    def test_all_five_packages_are_rendered_and_new_checkouts_are_locked(self):
        expected={'common_py','models_py','pipeline_py','research_py','orchestrator_py'}
        self.assertEqual(set(mf.PYTHON_COMPONENTS),expected)
        lock=mf.freeze(mf.read(ROOT/'suite.json'),'a'*40,lambda *_:'b'*40)
        with tempfile.TemporaryDirectory() as tmp:
            mf.render(lock,Path(tmp))
            projects=mf.read(Path(tmp)/'python.json')['projects']
            self.assertEqual(len(projects),5)
            self.assertEqual({Path(p['path']).name for p in projects},
                             {Path(lock['components'][key]['path']).name for key in expected})
        output=mf.outputs(lock);workflow=(ROOT/'.github/workflows/build-python.yml').read_text()
        action=(ROOT/'.github/actions/prepare-suite/action.yml').read_text()
        for key in ('models_py','orchestrator_py'):
            for field in ('repository','ref','path'):
                self.assertIn(f'needs.plan.outputs.{key}_{field}',workflow)
                self.assertIn(f'steps.plan.outputs.{key}_{field}',workflow)
                self.assertIn(f'steps.plan.outputs.{key}_{field}',action)
            self.assertEqual(output[key+'_ref'],lock['components'][key]['commit'])
        self.assertEqual(workflow.count('token: ${{ secrets.SUITE_READ_TOKEN || github.token }}'),7)
        self.assertIn('repository: ${{ needs.plan.outputs.simulator_cpp_repository }}',workflow)
        self.assertIn("steps.reuse.outputs.reused != 'true' && matrix.profile == 'base'",workflow)

    def test_new_dependencies_and_python_corridor_are_suite_versioned(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            for component,name in mf.PYTHON_COMPONENTS.items():
                source=root/component;source.mkdir()
                dependencies=['mt5-trading-models>=0.2.0','mt5-trading-pipeline>=0.1.0','PyYAML>=6.0.2'] if component=='orchestrator_py' else []
                (source/'pyproject.toml').write_text('[build-system]\nrequires=["hatchling"]\nbuild-backend="hatchling.build"\n[project]\nname='+json.dumps(name)+'\nversion="0.2.0"\nrequires-python=">=3.12"\ndependencies='+json.dumps(dependencies)+'\n')
                info={'python_version':'1.0.0rc2','component':component,'version':'v1.0.0-rc2'}
                versioning.prepare_python(source,info,set(mf.PYTHON_COMPONENTS.values()),['3.12','3.13','3.14'])
                metadata=tomllib.loads((source/'pyproject.toml').read_text())['project']
                self.assertEqual(metadata['version'],'1.0.0rc2')
                self.assertEqual(metadata['requires-python'],'>=3.12')
                if component=='orchestrator_py':
                    self.assertEqual(metadata['dependencies'],['mt5-trading-models==1.0.0rc2','mt5-trading-pipeline==1.0.0rc2','PyYAML>=6.0.2'])

    def test_installed_wheel_contract_rejects_missing_or_duplicate_models(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);folder=root/'python/wheels';folder.mkdir(parents=True)
            mf.write(root/'suite.lock.json',mf.read(ROOT/'suite.json'))
            records=[]
            for component,name in mf.PYTHON_COMPONENTS.items():
                path=folder/(name+'.whl')
                with zipfile.ZipFile(path,'w') as z:
                    z.writestr(name+'.dist-info/METADATA','Metadata-Version: 2.3\nName: '+name+'\nVersion: 1.0.0rc2\n')
                records.append({'file':path.name,'component':component,'name':name,'sha256':hashlib.sha256(path.read_bytes()).hexdigest()})
            config={'wheels':records,'python_version':'1.0.0rc2'}
            self.assertEqual(len(bootstrap.wheel_contract(root,config)),5)
            for missing in ('models_py','orchestrator_py'):
                incomplete=[r for r in records if r['component']!=missing]
                for subset in (incomplete,incomplete+[incomplete[0]]):
                    with self.subTest(missing=missing,count=len(subset)),self.assertRaisesRegex(ValueError,'every own Python wheel exactly once'):
                        bootstrap.wheel_contract(root,{**config,'wheels':subset})

if __name__=='__main__':unittest.main()


def test_external_runtime_doctor(monkeypatch):
    lock = {'components': {'example': {'python_metadata': {'external_runtime': {
        'download': {'commands': ['node', 'npx'], 'package': 'example@1.0.0'}}}}}}
    monkeypatch.setattr(bootstrap.shutil, 'which', lambda cmd: '/bin/node' if cmd == 'node' else None)
    status = bootstrap.external_runtime_status(lock)['example/download']
    assert status['commands'] == {'node': '/bin/node', 'npx': None}
    assert not status['commands_available']
    assert not status['package_verified']
