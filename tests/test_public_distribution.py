import sys
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import marketforge as mf

class PublicDistributionTests(unittest.TestCase):
    def test_private_sources_are_not_frozen_or_built(self):
        manifest = mf.read(ROOT / 'suite.json')
        calls = []
        lock = mf.freeze(manifest, 'a'*40, lambda repo, ref: (calls.append(repo) or 'b'*40))
        self.assertNotIn('dsl_sources', lock)
        self.assertEqual(set(calls), {x['repository'] for x in manifest['components'].values()})
        self.assertFalse(any(x.rsplit('/', 1)[-1] in {'mt5-models', 'mt5-orchestrations', 'mt5-research-queries'} for x in calls))
        self.assertNotIn('marketforge-dsl', mf.expected_cells(lock))
        self.assertFalse(any(k.startswith('dsl_') for k in mf.outputs(lock)))
        with self.assertRaisesRegex(ValueError, 'Private DSL'):
            mf.freeze({**manifest, 'dsl_sources': {'models': {}}}, 'a'*40, lambda *_: self.fail('unexpected checkout'))
        workflow = (ROOT / '.github/workflows/build-suite.yml').read_text()
        self.assertNotIn('dsl-release', workflow)
        self.assertNotIn('run_dsl_release', workflow)
        self.assertNotIn('minimize_dsl_wheelhouse', (ROOT / '.github/workflows/build-python.yml').read_text())

    def test_private_repositories_cannot_be_runtime_components(self):
        for name in ('mt5-models', 'mt5-orchestrations', 'mt5-research-queries'):
            manifest = mf.read(ROOT / 'suite.json')
            manifest['components']['models_py']['repository'] = 'develloup/' + name
            with self.subTest(name=name), self.assertRaisesRegex(ValueError, 'Private content'):
                mf.freeze(manifest, 'a'*40, lambda *_: self.fail('unexpected checkout'))
