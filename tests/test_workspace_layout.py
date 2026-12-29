"""Suite consumes a pinned workspace contract, not today's physical names."""
import copy
import importlib.util
import json
from pathlib import Path, PureWindowsPath
import sys
import tempfile
import unittest
from unittest.mock import patch
from component_metadata_fixture import workspace_source

ROOT = Path(__file__).resolve().parents[1]

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

pack = load('workspace_package', 'tools/package_suite.py')
mf = pack.mf
ws = mf.workspace
bootstrap = load('workspace_bootstrap', 'packaging/python/setup.py')

class WorkspaceContractTests(unittest.TestCase):
    def source(self):
        value = json.loads(workspace_source(mf))
        value['names'].update(experts='Strategies', market_store='Quotes', config='Settings',
                              logs='Journal', libraries='SharedLibraries', inference='Backends',
                              research='ResearchData')
        value['workspace_directories'].append('research')
        value['workspace_environment'].update(market_store='MT5_QUOTES_ROOT', research='MT5_RESEARCH_ROOT')
        value['names']['catalog'] = 'private.db'
        return json.dumps(value).encode()

    def lock(self):
        lock = {'version':'v7.8.9-rc1', 'runtime_layout':'marketforge-v1',
                'build':{'workspace_source':'component'},
                'components':{'common_py':{'repository':'example/common', 'commit':'b'*40}}}
        calls = []
        def loader(repo, commit):
            calls.append((repo, commit))
            return self.source()
        mf.freeze_workspace(lock, loader)
        self.assertEqual(calls, [('example/common', 'b'*40)])
        return lock

    def test_extension_and_rename_propagate_to_bootstrap_and_nsis(self):
        lock = self.lock()
        self.assertNotIn('catalog', lock['workspace_layout']['layout']['names'])
        config = {**lock, 'lock_digest':mf.digest(lock)}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            with patch.dict('os.environ', {'MARKETFORGE_HOME':d}):
                self.assertEqual(bootstrap.initialize_user(config), root)
                self.assertEqual(bootstrap.pointer(config), ws.environment_pointer(lock, root))
                self.assertEqual(bootstrap.venv_root(config), ws.venv_directory(lock, root))
            for name in ('Strategies', 'Quotes', 'ResearchData', 'Settings', 'Journal'):
                self.assertTrue((root/name).is_dir(), name)
            self.assertFalse((root/'Experts').exists())
            self.assertTrue((root/'SharedLibraries/Backends/lightgbm').is_dir())
            env = ws.environment(lock, root)
            self.assertEqual(env['MT5_QUOTES_ROOT'], str(root/'Quotes'))
            self.assertEqual(env['MT5_RESEARCH_ROOT'], str(root/'ResearchData'))
            self.assertNotIn('MT5_STORE', env)
        script = pack.workspace_nsis(lock)
        self.assertIn('!define MF_WORKSPACE_EXPERTS "Strategies"', script)
        self.assertIn('CreateDirectory "$0\\ResearchData"', script)
        self.assertNotIn('CreateDirectory "$0\\Experts"', script)
        self.assertEqual(ws.inference(lock, PureWindowsPath('C:/workspace'), 'lightgbm'),
                         PureWindowsPath('C:/workspace/SharedLibraries/Backends/lightgbm'))

    def test_source_and_projection_integrity(self):
        lock = self.lock()
        ws.verify_source(lock, self.source())
        ws.verify_source(lock, self.source().replace(b'\n', b'\r\n'))
        for field in ('commit', 'sha256'):
            bad = copy.deepcopy(lock)
            bad['workspace_layout']['source'][field] = 'a' * (40 if field=='commit' else 64)
            with self.assertRaises(ValueError):
                ws.verify_source(bad, self.source())
        bad = copy.deepcopy(lock)
        record = bad['workspace_layout']
        record['layout']['names']['experts'] = 'Wrong'
        with self.assertRaises(ValueError):
            ws.layout(bad, required=True)
        record['layout_sha256'] = ws.digest(record['layout'])
        with self.assertRaises(ValueError):
            ws.verify_source(bad, self.source())
        with self.assertRaises(ValueError):
            mf.freeze_workspace(lock, lambda repo, commit: self.source()+b' ')

    def test_unsafe_registry_and_missing_projection(self):
        for name in ('../escape', 'CON', 'bad.', 'Quotes'):
            raw = json.loads(self.source())
            raw['names']['experts'] = name
            with self.subTest(name=name), self.assertRaises(ValueError):
                ws.project(json.dumps(raw).encode())
        raw = json.loads(self.source())
        raw['workspace_environment']['research'] = raw['workspace_environment']['market_store']
        with self.assertRaises(ValueError):
            ws.project(json.dumps(raw).encode())
        with self.assertRaises(ValueError):
            ws.layout({'build':{'workspace_source':'component'}}, required=True)
        self.assertEqual(ws.name({}, 'experts'), ws.LEGACY_LAYOUT['names']['experts'])

    def test_installed_projection_must_match_lock(self):
        lock = self.lock()
        config = {'version':lock['version'], 'runtime_layout':lock['runtime_layout'],
                  'lock_digest':mf.digest(lock), 'workspace_layout':lock['workspace_layout'],
                  'python_environment':ws.python_environment_projection(lock),
                  'supported_versions':[f'{sys.version_info.major}.{sys.version_info.minor}']}
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            (root/'python').mkdir()
            (root/'suite.lock.json').write_text(json.dumps(lock))
            path = root/'python/distribution.json'
            path.write_text(json.dumps(config))
            self.assertEqual(bootstrap.configuration(root), config)
            config['python_environment']['pointer'] = 'Wrong/pointer.txt'
            path.write_text(json.dumps(config))
            with self.assertRaisesRegex(ValueError, 'Python paths'):
                bootstrap.configuration(root)

if __name__ == '__main__':
    unittest.main()
