"""Only Suite orchestration and opaque artifact transport are tested here."""
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import replay_fixture_transport as fixture


class ReplayFixtureTransportTests(unittest.TestCase):
    def test_generator_and_delivery_on_both_platforms(self):
        for windows in (False, True):
            with self.subTest(windows=windows), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                build = root / 'common-build'; build.mkdir()
                generator = build / (fixture.GENERATOR + ('.exe' if windows else ''))
                generator.write_bytes(b'fake executable')
                native = root / 'native-cell'
                reports = native / fixture.NATIVE_REPORTS; reports.mkdir(parents=True)
                data = root / 'run' / 'store'
                calls = []
                def run(command):
                    calls.append(command)
                    data.mkdir(parents=True)
                    (data / 'opaque.bin').write_bytes(b'common-owned data')
                self.assertEqual(fixture.generate(build, data, reports, windows=windows, run=run), data)
                self.assertEqual(calls, [[generator, data]])
                archive = reports / fixture.ARCHIVE_NAME
                original = archive.read_bytes()
                # Simulation output must not become part of the frozen fixture.
                (data / 'opaque.bin').write_bytes(b'changed working copy')
                installer = root / 'installer-cell'; installer.mkdir()
                fixture.stage(native, installer)
                self.assertEqual((installer / fixture.ARCHIVE_NAME).read_bytes(), original)
                restored = root / 'relocated data ü' / 'store'
                self.assertEqual(fixture.restore(installer, restored), restored)
                self.assertEqual((restored / 'opaque.bin').read_bytes(), b'common-owned data')
                with self.assertRaisesRegex(ValueError, 'destination must not exist'):
                    fixture.restore(installer, restored)
                with self.assertRaisesRegex(ValueError, 'destination must be new'):
                    fixture.stage(native, installer)

    def test_missing_failed_empty_and_unsafe_inputs_are_not_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            reports = root / 'reports'; reports.mkdir()
            store = root / 'store'
            with self.assertRaisesRegex(ValueError, 'Missing Common test-support generator'):
                fixture.generate(root, store, reports, windows=False, run=lambda _: self.fail('unexpected invocation'))
            (root / fixture.GENERATOR).touch()
            def failed(_): raise RuntimeError('generator failed')
            with self.assertRaisesRegex(RuntimeError, 'generator failed'):
                fixture.generate(root, store, reports, windows=False, run=failed)
            self.assertFalse((reports / fixture.ARCHIVE_NAME).exists())
            with self.assertRaisesRegex(ValueError, 'did not produce'):
                fixture.generate(root, store, reports, windows=False, run=lambda _: store.mkdir())
            with self.assertRaisesRegex(ValueError, 'Missing Common replay fixture archive'):
                fixture.restore(root, root / 'missing')
            with zipfile.ZipFile(root / fixture.ARCHIVE_NAME, 'w') as archive:
                archive.writestr('../outside', b'bad')
            with self.assertRaisesRegex(ValueError, 'Unsafe archive entry'):
                fixture.restore(root, root / 'unsafe')
            self.assertFalse((root / 'outside').exists())
            with zipfile.ZipFile(root / fixture.ARCHIVE_NAME, 'w'):
                pass
            with self.assertRaisesRegex(ValueError, 'Empty Common replay fixture archive'):
                fixture.restore(root, root / 'empty')
