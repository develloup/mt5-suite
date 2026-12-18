import importlib.util
from pathlib import Path
import tempfile
import unittest
import zipfile

spec = importlib.util.spec_from_file_location('artifact_archive', Path(__file__).resolve().parents[1] / 'tools/artifact_archive.py')
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class ArchiveTests(unittest.TestCase):
    def test_roundtrip(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / 'root'
            root.mkdir()
            (root / '.hidden').write_bytes(b'payload')
            (root / 'empty').mkdir()
            archive = root.with_suffix('.zip')
            m.pack(root, archive)
            out = root.with_name('out')
            m.unpack(archive, out)
            self.assertEqual((out / '.hidden').read_bytes(), b'payload')
            self.assertTrue((out / 'empty').is_dir())
            with self.assertRaises(ValueError):
                m.unpack(archive, out)

    def test_unsafe(self):
        with tempfile.TemporaryDirectory() as tmp:
            archive = Path(tmp) / 'bad.zip'
            out = Path(tmp) / 'out'
            for name in ('../escape', '/absolute', 'C:/bad', 'a\\b', '//server/share', 'a/../b'):
                with self.subTest(name=name):
                    # ZipInfo normalizes native separators on Windows. Write a
                    # raw ZIP member name instead, to test the actual input.
                    entry = zipfile.ZipInfo('placeholder')
                    entry.filename = name
                    entry.orig_filename = name
                    with zipfile.ZipFile(archive, 'w') as z:
                        z.writestr(entry, 'bad')
                    with self.assertRaisesRegex(ValueError, 'Unsafe archive entry'):
                        m.unpack(archive, out)
                    self.assertFalse(out.exists())

    def test_patterns(self):
        self.assertEqual(m.select_assets({'b.zip': 1, 'a.zip': 2, 'x.json': 3}, '*.zip'), ['a.zip', 'b.zip'])
        with self.assertRaises(ValueError):
            m.select_assets({}, '*')
