import importlib.util
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('marketforge', ROOT / 'tools/marketforge.py')
mf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mf)


class ComponentProfiles(unittest.TestCase):
    def test_freeze_reads_exact_commits_and_records_metadata(self):
        manifest = mf.read(ROOT / 'suite.json')
        names = {manifest['components'][key]['repository']: name for key, name in mf.PYTHON_COMPONENTS.items()}
        calls = []
        def loader(repo, commit):
            calls.append((repo, commit))
            return f'[project]\nname="{names[repo]}"\nrequires-python=">=3.12"\n[project.optional-dependencies]\nfull=[]\n'.encode()
        lock = mf.freeze(manifest, 'a'*40, lambda *_: 'b'*40, loader)
        self.assertEqual(len(calls), 5)
        self.assertTrue(all(commit == 'b'*40 for _, commit in calls))
        for key in mf.PYTHON_COMPONENTS:
            entry = lock['components'][key]
            self.assertEqual(entry['python_metadata']['requires_python'], '>=3.12')
            self.assertEqual(mf.selected_profile(entry, 'full', True, component=True), ['full'])
            self.assertEqual(mf.selected_profile(entry, 'base', False, component=True), [])

    def test_incompatible_metadata_and_missing_full_rejected(self):
        raw = b'[project]\nname="example"\nrequires-python=">=3.14"\n[project.optional-dependencies]\nfull=[]\n'
        with self.assertRaisesRegex(ValueError, 'does not support'):
            mf.component_metadata(raw, 'example', ['3.12', '3.14'])
        with self.assertRaisesRegex(ValueError, 'missing component full'):
            mf.component_metadata(raw.replace(b'3.14', b'3.12').replace(b'full=[]', b'dev=[]'), 'example', ['3.12'])

    def test_manifest_cannot_override_component_extras(self):
        manifest = mf.read(ROOT / 'suite.json')
        manifest['components']['common_py']['extras'] = {'full': ['obsolete']}
        with self.assertRaisesRegex(ValueError, 'cannot declare Suite extras'):
            mf.validate(manifest)

    def test_external_runtime_is_component_owned(self):
        raw = b'''[project]
name="example"
requires-python=">=3.12"
[project.optional-dependencies]
full=[]
[tool.marketforge.external-runtime.download]
commands=["node", "npx"]
package="example@1.0.0"
'''
        record = mf.component_metadata(raw, 'example', ['3.12'])
        self.assertEqual(record['external_runtime']['download']['commands'], ['node', 'npx'])
        with self.assertRaisesRegex(ValueError, 'invalid external runtime'):
            mf.component_metadata(raw.replace(b'"node"', b'"../node"'), 'example', ['3.12'])
