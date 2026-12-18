import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from native_dependency_fingerprint import dependency_fingerprint


class NativeDependencyFingerprintTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        (self.root / 'cpp/triplets').mkdir(parents=True)
        self.manifest = self.root / 'cpp/vcpkg.json'
        self.manifest.write_text(json.dumps({'builtin-baseline': 'a'*40, 'dependencies': ['arrow']}))
        self.triplet = self.root / 'cpp/triplets/linux.cmake'
        self.triplet.write_text('set(VCPKG_BUILD_TYPE release)')
        self.lock = {'version': 'v1.1.0-rc2', 'suite_commit': 'b'*40,
                     'dependencies': {'vcpkg': {'repository': 'microsoft/vcpkg', 'commit': 'a'*40}},
                     'components': {'common_cpp': {'commit': 'c'*40}}}
        self.env = {'compiler': 'gcc14', 'image': '123'}

    def digest(self, lock=None, env=None):
        return dependency_fingerprint(self.lock if lock is None else lock, self.root,
                                      self.env if env is None else env)

    def test_release_and_component_changes_do_not_invalidate_dependency_cache(self):
        changed = copy.deepcopy(self.lock)
        changed.update(version='v1.1.0-rc3', suite_commit='d'*40, components={})
        self.assertEqual(self.digest(), self.digest(changed))

    def test_toolchain_and_recipe_changes_invalidate(self):
        original = self.digest()
        self.assertNotEqual(original, self.digest(env=dict(self.env, compiler='gcc15')))
        self.triplet.write_text('set(VCPKG_BUILD_TYPE debug)')
        self.assertNotEqual(original, self.digest())
        original = self.digest()
        self.manifest.write_text(json.dumps({'builtin-baseline': 'a'*40, 'dependencies': ['zlib']}))
        self.assertNotEqual(original, self.digest())

    def test_baseline_mismatch_and_missing_environment_fail_closed(self):
        changed = copy.deepcopy(self.lock)
        changed['dependencies']['vcpkg']['commit'] = 'e'*40
        with self.assertRaisesRegex(ValueError, 'baseline mismatch'):
            self.digest(changed)
        with self.assertRaises(ValueError):
            self.digest(env={})

    def test_workflow_uses_measured_namespace(self):
        workflow = (Path(__file__).resolve().parents[1] / '.github/workflows/build-cpp.yml').read_text()
        self.assertIn('tools/native_dependency_fingerprint.py', workflow)
        self.assertIn('mt5-native-v4-${{ runner.os }}-${{ steps.native-identity.outputs.fingerprint }}-', workflow)
        self.assertNotIn("hashFiles('cpp/vcpkg.json', 'cpp/triplets/**', 'suite.json')", workflow)
