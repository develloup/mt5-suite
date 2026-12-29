import importlib.util
from pathlib import Path
import subprocess
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('example_sources', Path(__file__).resolve().parents[1]/'tools/example_sources.py')
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)


class ExampleSourcesTests(unittest.TestCase):
    def test_export_committed_sources_only(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            repo = root/'repo'
            repo.mkdir()
            subprocess.run(['git', 'init', '-q', str(repo)], check=True)
            (repo/'src').mkdir()
            (repo/'src/main.cpp').write_text('committed')
            (repo/'CMakeLists.txt').write_text('project(example)')
            (repo/'secret.txt').write_text('excluded')
            subprocess.run(['git', 'add', '.'], cwd=repo, check=True)
            subprocess.run(['git', '-c', 'user.name=Test', '-c', 'user.email=test@example.invalid', 'commit', '-qm', 'fixture'], cwd=repo, check=True)
            (repo/'src/main.cpp').write_text('modified')
            (repo/'src/untracked.cpp').write_text('untracked')
            target = root/'data'
            folders = {'ea': 'Strategies', 'indicator': 'Charts', 'inference': 'Predictors'}
            module.export(dict.fromkeys(folders, repo), target, folders=folders)
            for folder in folders.values():
                self.assertEqual((target/folder/'src/main.cpp').read_text(), 'committed')
                self.assertFalse((target/folder/'src/untracked.cpp').exists())
                self.assertFalse((target/folder/'secret.txt').exists())

    def test_installed_project_presets(self):
        import json
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);project=root/'project';project.mkdir()
            (project/'CMakeLists.txt').write_text('project(demo)\nset(CMAKE_CXX_STANDARD 23)\n')
            sdk=root/'sdk';(sdk/'examples').mkdir(parents=True)
            (sdk/'examples/CMakePresets.json').write_text(json.dumps({'configurePresets':[{'cacheVariables':{}}], 'testPresets':[]}))
            module.configure_program_project(project,sdk)
            self.assertIn('MarketForgeSDK.cmake',(project/'CMakeLists.txt').read_text())
            self.assertEqual(json.loads((project/'CMakePresets.json').read_text())['configurePresets'][0]['cacheVariables']['BUILD_TESTING'],'OFF')
