from pathlib import Path
import sys
import tempfile
import unittest
import shutil

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from artifact_archive import pack
from release_package_bundle import fetch_inputs, publish_outputs


class Store:
    def __init__(self, root):
        self.root = root

    def assets(self):
        return {p.name: {'digest': 'test'} for p in self.root.glob('*.zip')}

    def get(self, name, destination, digest):
        if digest != 'test':
            raise ValueError('digest')
        shutil.copyfile(self.root / name, destination)

    def put(self, name, source):
        shutil.copyfile(source, self.root / name)


class PackageBundleTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            remote = root / 'remote'; remote.mkdir()
            source = root / 'source'; source.mkdir()
            (source / 'summary.json').write_text('{}')
            store = Store(remote)
            for name in ('marketforge-python-linux-3.14-base', 'marketforge-python-linux-3.14-full', 'marketforge-cpp-linux'):
                pack(source, remote / (name + '.zip'))
            lock = {'build': {'linux_runner': 'linux', 'windows_runner': 'windows', 'tool_python': '3.14'},
                    'python': {'supported_versions': ['3.14'], 'profiles': ['base', 'full']}}
            fetch_inputs(store, lock, 'dsl', 'linux', root)
            fetch_inputs(store, lock, 'installer', 'linux', root)
            self.assertTrue((root / 'dsl-python/summary.json').is_file())
            self.assertTrue((root / 'package-input/python/marketforge-python-linux-3.14-full/summary.json').is_file())
            self.assertTrue((root / 'package-input/native/summary.json').is_file())
            (root / 'suite-packaging/dist').mkdir(parents=True)
            with self.assertRaisesRegex(ValueError, 'Missing installer'):
                publish_outputs(store, 'installer', 'linux', root)
            (root / 'suite-packaging/dist/setup.deb').write_bytes(b'package')
            publish_outputs(store, 'installer', 'linux', root)
            self.assertTrue((remote / 'marketforge-installers-linux.zip').is_file())
            (root / 'dsl-release').mkdir()
            (root / 'dsl-release/config.zip').write_bytes(b'config')
            (root / 'dsl-python-runtime.json').write_text('{}')
            publish_outputs(store, 'dsl', 'linux', root)
            self.assertTrue((remote / 'marketforge-dsl.zip').is_file())
            self.assertTrue((remote / 'marketforge-dsl-runtime.zip').is_file())
