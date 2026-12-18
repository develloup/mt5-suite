import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from python_release_bundle import put_python


class PythonReleaseBundleTests(unittest.TestCase):
    def test_selected_outputs(self):
        class Store:
            def put(self, name, archive):
                with zipfile.ZipFile(archive) as z:
                    return sorted(n for n in z.namelist() if not n.endswith('/'))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for name in ('report.json', 'dist/pkg/a.whl', 'wheelhouse/b.whl', 'venv/secret.txt'):
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text('fixture')
            self.assertEqual(put_python(Store(), 'python.zip', root),
                             ['dist/pkg/a.whl', 'report.json', 'wheelhouse/b.whl'])

    def test_empty_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, 'No Python'):
                put_python(None, 'python.zip', tmp)
