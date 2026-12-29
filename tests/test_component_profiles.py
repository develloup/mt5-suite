import copy
import importlib.util
from pathlib import Path
import unittest
from component_metadata_fixture import TEST_VERSION, metadata_loader

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('marketforge', ROOT / 'tools/marketforge.py')
mf = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mf)


class ComponentProfiles(unittest.TestCase):
    def test_freeze_reads_exact_commits_and_records_metadata(self):
        manifest = mf.read(ROOT / 'suite.json')
        load = metadata_loader(mf, manifest)
        calls = []
        def loader(repo, commit):
            calls.append((repo, commit))
            return load(repo, commit)
        lock = mf.freeze(manifest, 'a'*40, lambda *_: 'b'*40, loader)
        self.assertEqual(lock['build']['dukascopy_node'], TEST_VERSION)
        self.assertNotIn('dukascopy_node', manifest['build'])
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

    def test_component_runtime_policy_rejects_manual_override_and_missing_node(self):
        manifest = mf.read(ROOT / 'suite.json')
        self.assertEqual(manifest['build']['external_runtime_source'], 'component')
        self.assertNotIn('dukascopy_node', manifest['build'])
        override = copy.deepcopy(manifest)
        override['build']['dukascopy_node'] = TEST_VERSION
        with self.assertRaisesRegex(ValueError, 'cannot pin component-owned'):
            mf.validate(override)
        missing_node = copy.deepcopy(manifest)
        missing_node['build'].pop('node_runtime')
        with self.assertRaisesRegex(ValueError, 'managed Node'):
            mf.validate(missing_node)

    def test_missing_or_unpinned_component_requirement_is_rejected(self):
        manifest = mf.read(ROOT / 'suite.json')
        common = manifest['components']['common_py']['repository']
        load = metadata_loader(mf, manifest)
        for package in (None, 'latest', 'dukascopy-node@latest',
                        'dukascopy-node@^7.0.0', 'other-package@7.8.9'):
            def loader(repository, commit):
                raw = load(repository, commit)
                if repository != common:
                    return raw
                if package is None:
                    return raw.split(b'[tool.marketforge.external-runtime.dukascopy]')[0]
                return raw.replace(f'dukascopy-node@{TEST_VERSION}'.encode(), package.encode())
            with self.subTest(package=package), self.assertRaisesRegex(ValueError, 'exact dukascopy-node'):
                mf.freeze(manifest, 'a'*40, lambda *_: 'b'*40, loader)
        incomplete = mf.freeze(manifest, 'a'*40, lambda *_: 'b'*40)
        with self.assertRaisesRegex(ValueError, 'Missing pinned Common Python'):
            mf.freeze_dukascopy(incomplete, resolver=lambda *_: self.fail('unexpected npm resolution'))
        with self.assertRaisesRegex(ValueError, 'Missing pinned Common Python'):
            mf.dukascopy_record(incomplete, required=True)

    def test_conflicting_components_and_tampered_frozen_projection_fail(self):
        manifest = mf.read(ROOT / 'suite.json')
        load = metadata_loader(mf, manifest)
        research = manifest['components']['research_py']['repository']
        def loader(repository, commit):
            raw = load(repository, commit)
            if repository == research:
                raw += (b'[tool.marketforge.external-runtime.dukascopy]\n'
                        b'commands=["node", "npm", "npx"]\npackage="dukascopy-node@9.0.1"\n')
            return raw
        with self.assertRaisesRegex(ValueError, 'Conflicting Dukascopy runtime requirement: research_py'):
            mf.freeze(manifest, 'a'*40, lambda *_: 'b'*40, loader)
        lock = mf.freeze(manifest, 'a'*40, lambda *_: 'b'*40, load)
        for replacement in (None, '9.0.1'):
            broken = copy.deepcopy(lock)
            if replacement is None:
                broken['build'].pop('dukascopy_node')
            else:
                broken['build']['dukascopy_node'] = replacement
            with self.subTest(replacement=replacement), self.assertRaisesRegex(ValueError, 'differs from component metadata'):
                mf.validate(broken, locked=True)
