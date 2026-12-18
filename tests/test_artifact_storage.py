import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location('artifact_storage', Path(__file__).resolve().parents[1] / 'tools/artifact_storage.py')
storage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(storage)


class ArtifactStorageTests(unittest.TestCase):
    def test_preserve_dsl_base_and_acceptance(self):
        with tempfile.TemporaryDirectory() as tmp:
            bundle = Path(tmp)
            base = 'marketforge-python-linux-3.14-base'
            cpp = 'marketforge-cpp-linux'
            full = 'marketforge-python-linux-3.14-full'
            lock = {'version': 'v1.1.0', 'build': {'linux_runner': 'linux', 'tool_python': '3.14'}}
            summary = {'success': True, 'version': lock['version'], 'cells': [base, cpp, full, 'marketforge-installers-linux', 'marketforge-validation-linux', 'marketforge-dsl']}
            (bundle / 'suite.lock.json').write_text(json.dumps(lock))
            (bundle / 'summary.json').write_text(json.dumps(summary))
            self.assertEqual(storage.removable(bundle), {cpp, full})
            summary['success'] = False
            (bundle / 'summary.json').write_text(json.dumps(summary))
            with self.assertRaises(ValueError):
                storage.removable(bundle)
