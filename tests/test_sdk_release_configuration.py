"""Exercise the actual SDK configuration guard with CMake generators."""
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SDK = ROOT / 'packaging/sdk'


class ReleaseConfigurationTests(unittest.TestCase):
    def test_presets_and_triplets_are_release_only(self):
        presets = json.loads((SDK / 'examples/CMakePresets.json').read_text())
        for preset in presets['configurePresets']:
            variables = preset['cacheVariables']
            key = ('CMAKE_CONFIGURATION_TYPES' if preset['name'].startswith('windows')
                   else 'CMAKE_BUILD_TYPE')
            self.assertEqual(variables[key], 'Release')
        for kind in ('buildPresets', 'testPresets'):
            for preset in presets[kind]:
                if preset['name'].startswith('windows'):
                    self.assertEqual(preset['configuration'], 'Release')
        for triplet in (ROOT / 'cpp/triplets').glob('*.cmake'):
            self.assertIn('set(VCPKG_BUILD_TYPE release)', triplet.read_text())
        self.assertNotIn('CMAKE_MAP_IMPORTED_CONFIG_', (SDK / 'MarketForgeSDK.cmake').read_text())

    @unittest.skipUnless(shutil.which('cmake') and shutil.which('ninja'), 'CMake and Ninja required')
    def test_configuration_guard(self):
        # Exercise the real guard without needing a complete installed SDK or compiler.
        text = (SDK / 'MarketForgeSDK.cmake').read_text()
        guard = text[text.index('get_property(_mf_multi_config'):text.index('set(CMAKE_FIND_USE_PACKAGE_REGISTRY')]
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / 'CMakeLists.txt').write_text(
                'cmake_minimum_required(VERSION 3.28)\nproject(probe NONE)\n' + guard)
            for generator, key in [('Ninja', 'CMAKE_BUILD_TYPE'),
                                   ('Ninja Multi-Config', 'CMAKE_CONFIGURATION_TYPES')]:
                for value in ('Release', 'Debug', 'RelWithDebInfo', 'MinSizeRel', 'Release;RelWithDebInfo', ''):
                    with self.subTest(generator=generator, value=value):
                        result = subprocess.run(['cmake', '-S', str(root), '-B', str(root / 'build'),
                                                 '-G', generator, f'-D{key}={value}'],
                                                capture_output=True, text=True)
                        shutil.rmtree(root / 'build')
                        if value == 'Release':
                            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                        else:
                            self.assertNotEqual(result.returncode, 0)
                            self.assertIn('MarketForge SDK requires ' + key + '=Release', result.stderr)
