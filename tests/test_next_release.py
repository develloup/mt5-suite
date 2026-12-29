import base64
import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).parents[1]
spec = importlib.util.spec_from_file_location('next_release', ROOT / 'tools/next_release.py')
nr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(nr)
mf = nr.mf
REPO = 'example/mt5-suite'
PREFIX = 'repos/' + REPO


def fixture(version='v1.0.0-rc2'):
    value = mf.read(ROOT / 'suite.json')
    value['version'] = version
    value['verification'] = {'upgrade_from': None}
    return value


def content(value):
    return {'content': base64.b64encode(json.dumps(value).encode()).decode()}


class API:
    def __init__(self, base='v1.0.0'):
        historical = fixture(base + '-rc2')
        if nr.parts(base) < (1, 1, 0):
            historical['components'].pop('indicator_cpp')
        historical.pop("inference_backends", None);historical.pop("runtime_layout", None);historical["build"].pop("dukascopy_qualification_source", None);historical["build"].pop("external_runtime_source", None)
        candidate = mf.freeze(historical, 'a' * 40, lambda *_: 'b' * 40)
        candidate['python_dependencies'] = {
            cell: {name: mf.versions(candidate['version'])['python'] for name in nr.release.OWN_PYTHON}
            for cell in nr.release.expected_cells(candidate)
        }
        sha = 'c' * 40
        self.responses = {
            PREFIX + '/releases?per_page=100&page=1': [
                {'tag_name': base, 'draft': False, 'prerelease': False},
                {'tag_name': 'v99.0.0', 'draft': True, 'prerelease': False},
                {'tag_name': 'v99.0.0-rc1', 'draft': False, 'prerelease': True},
                {'tag_name': 'v98.0.0', 'draft': False, 'prerelease': True},
                {'tag_name': 'not-a-suite-release', 'draft': False, 'prerelease': False},
            ],
            PREFIX + '/git/ref/tags/' + base: {'object': {'type': 'commit', 'sha': sha}},
            PREFIX + '/contents/releases/' + base + '.json?ref=' + sha:
                content({'version': base, 'candidate': candidate, 'tooling_commit': 'd' * 40}),
            PREFIX + '/contents/suite.json?ref=' + sha:
                content(nr.release.stable_manifest(candidate, 'suite.json', 'd' * 40)),
        }
        self.calls = []

    def get(self, path, missing=False):
        self.calls.append(path)
        if path in self.responses:
            return self.responses[path]
        if missing:
            return None
        raise RuntimeError('Unexpected/missing API path: ' + path)


class NextReleaseTests(unittest.TestCase):
    def test_patch_minor_major_from_last_promoted_rc(self):
        for bump, expected in [('patch', 'v1.0.1-rc1'), ('minor', 'v1.1.0-rc1'),
                               ('major', 'v2.0.0-rc1')]:
            with self.subTest(bump=bump):
                current = fixture()
                previous = copy.deepcopy(current)
                new, result = nr.plan(API(), REPO, current, bump)
                self.assertEqual(current, previous)
                self.assertEqual(new['version'], expected)
                self.assertEqual(new['verification'], {'upgrade_from': 'v1.0.0'})
                self.assertEqual({k:v for k,v in current.items() if k not in ('version','verification')},
                                 {k:v for k,v in new.items() if k not in ('version','verification')})
                self.assertTrue(result['changed'])

    def test_historical_receipt_without_dsl(self):
        api = API()
        suffix = '?ref=' + 'c' * 40
        receipt_path = PREFIX + '/contents/releases/v1.0.0.json' + suffix
        manifest_path = PREFIX + '/contents/suite.json' + suffix
        receipt = json.loads(base64.b64decode(api.responses[receipt_path]['content']))
        candidate = receipt['candidate']
        candidate.pop('dsl_sources')
        stable = json.loads(base64.b64decode(api.responses[manifest_path]['content']))
        stable.pop('dsl_sources')
        stable['promotion']['candidate_digest'] = mf.digest(candidate)
        api.responses[receipt_path] = content(receipt)
        api.responses[manifest_path] = content(stable)
        current = fixture('v1.1.0-rc1')
        current['verification']['upgrade_from'] = 'v1.0.0'
        new, result = nr.plan(api, REPO, current, 'minor')
        self.assertEqual(new, current)
        self.assertFalse(result['changed'])
        with self.assertRaisesRegex(ValueError, 'DSL'):
            mf.validate(candidate, locked=True)
        candidate['version'] = 'v1.1.0-rc1'
        with self.assertRaises(ValueError):
            mf.validate(candidate, locked=True, historical_receipt=True)

    def test_numeric_version_order_and_pagination(self):
        api = API('v1.10.0')
        endpoint = PREFIX + '/releases?per_page=100&page='
        newest = api.responses[endpoint+'1'][0]
        api.responses[endpoint+'1'] = [
            {'tag_name': 'v1.9.' + str(i), 'draft': False, 'prerelease': False}
            for i in range(100)
        ]
        api.responses[endpoint+'2'] = [newest, {'tag_name': 'v1.9.999', 'draft': False, 'prerelease': False}]
        self.assertEqual(nr.published_base(api, REPO), 'v1.10.0')

    def test_semver_carry_and_rc_increment(self):
        self.assertEqual(nr.prepare_manifest(fixture('v1.9.99-rc3'), 'v1.9.99', 'minor')['version'], 'v1.10.0-rc1')
        self.assertEqual(nr.prepare_manifest(fixture('v1.1.0-rc99'), 'v1.0.0', 'rc')['version'], 'v1.1.0-rc100')

    def test_prepared_minor_is_noop(self):
        current = fixture('v1.1.0-rc1')
        current['verification']['upgrade_from'] = 'v1.0.0'
        new, result = nr.plan(API(), REPO, current, 'minor')
        self.assertEqual(current, new)
        self.assertFalse(result['changed'])

    def test_open_cycle_cannot_be_reset_or_replaced(self):
        for current, bump in [('v1.1.0-rc2', 'minor'), ('v1.1.0-rc1', 'major'),
                              ('v1.0.0-rc2', 'rc'), ('v0.9.0-rc1', 'minor')]:
            with self.subTest(current=current, bump=bump), self.assertRaises(ValueError):
                nr.prepare_manifest(fixture(current), 'v1.0.0', bump)

    def test_refuse_lock_or_promoted_manifest(self):
        for key in ('suite_commit', 'promotion', 'python_dependencies'):
            current = fixture()
            current[key] = {}
            with self.assertRaisesRegex(ValueError, 'maintained manifest'):
                nr.prepare_manifest(current, 'v1.0.0', 'minor')

    def test_existing_tag_draft_or_rc_is_not_reused(self):
        for path, response in [
            ('/git/ref/tags/v1.1.0', {'object': {'type': 'commit', 'sha': 'e'*40}}),
            ('/git/ref/tags/v1.1.0-rc1', {'object': {'type': 'commit', 'sha': 'e'*40}}),
            ('/releases/tags/v1.1.0', {'draft': True}),
            ('/contents/candidates/v1.1.0-rc1.json?ref=marketforge-candidates', content({'version': 'v1.1.0-rc1'})),
        ]:
            api = API()
            api.responses[PREFIX+path] = response
            with self.subTest(path=path), self.assertRaisesRegex(ValueError, 'already'):
                nr.plan(api, REPO, fixture(), 'minor')

    def test_explicit_base_is_assertion_and_no_stable_fails_closed(self):
        with self.assertRaisesRegex(ValueError, 'not v0.9.0'):
            nr.plan(API(), REPO, fixture(), 'minor', 'v0.9.0')
        api = API()
        api.responses[PREFIX+'/releases?per_page=100&page=1'] = []
        with self.assertRaisesRegex(ValueError, 'No published stable'):
            nr.plan(api, REPO, fixture(), 'minor')

    def test_invalid_receipt_or_recipe_fails_closed(self):
        api = API()
        path = PREFIX+'/contents/releases/v1.0.0.json?ref='+'c'*40
        api.responses[path] = content({'version': 'v0.9.0'})
        with self.assertRaisesRegex(ValueError, 'receipt'):
            nr.published_base(api, REPO)
        api = API()
        path = PREFIX+'/contents/suite.json?ref='+'c'*40
        api.responses[path] = content(fixture())
        with self.assertRaisesRegex(ValueError, 'manifest'):
            nr.published_base(api, REPO)

    def test_cli_default_is_read_only_write_updates_only_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'suite.json'
            path.write_text(json.dumps(fixture()), encoding='utf-8')
            original = path.read_bytes()
            args = ['next_release.py', '--manifest', str(path), '--repository', REPO, '--bump', 'minor']
            with patch.object(nr.release, 'GitHub', return_value=API()):
                with patch('sys.argv', args):
                    self.assertEqual(nr.main(), 0)
                    self.assertEqual(path.read_bytes(), original)
                with patch('sys.argv', args+['--write']):
                    self.assertEqual(nr.main(), 0)
            self.assertEqual(mf.read(path)['version'], 'v1.1.0-rc1')
            self.assertEqual(list(Path(d).iterdir()), [path])

    def test_failed_write_attempt_does_not_change_manifest(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/'suite.json'
            original = json.dumps(fixture()).encode()
            path.write_bytes(original)
            with patch.object(nr.os, 'replace', side_effect=OSError('failure')):
                with self.assertRaises(OSError):
                    nr.atomic_write(path, fixture('v1.1.0-rc1'))
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(list(Path(d).iterdir()), [path])


if __name__ == '__main__':
    unittest.main()
