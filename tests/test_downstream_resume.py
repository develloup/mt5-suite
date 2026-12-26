import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import downstream_resume as dr


class DownstreamResumeTests(unittest.TestCase):
    def test_dependency_selection(self):
        lock = {'build': {'linux_runner': 'linux', 'windows_runner': 'win', 'tool_python': '3.14'},
                'python': {'supported_versions': ['3.14'], 'profiles': ['base', 'full']}}
        self.assertEqual(dr.inputs(lock, 'dsl', 'linux'), ['marketforge-python-linux-3.14-base.zip'])
        self.assertEqual(len(dr.inputs(lock, 'installer', 'win')), 3)
        self.assertEqual(dr.inputs(lock, 'verify', 'win'), ['marketforge-installers-win.zip'])
        with self.assertRaises(ValueError):
            dr.inputs(lock, 'dsl', 'win')

    def test_missing_dependencies_are_reported_together(self):
        lock = {'build': {'linux_runner': 'linux', 'windows_runner': 'win', 'tool_python': '3.14'},
                'python': {'supported_versions': ['3.14'], 'profiles': ['base', 'full']}}
        store = Mock()
        store.assets.return_value = {dr.ASSET: {}}
        with self.assertRaisesRegex(ValueError, 'missing marketforge-cpp-win.zip, marketforge-python-win-3.14-base.zip, marketforge-python-win-3.14-full.zip'):
            dr.context(store, lock, 'installer', 'win', '.')
        store.verify_metadata.assert_not_called()

    def test_group_decisions_and_context(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / '.marketforge').mkdir()
            output = root / 'output'
            ctx = {'environment': {'python': 'test'}, 'dependencies': {}}
            with patch.dict(os.environ, {'GITHUB_OUTPUT': str(output)}), \
                    patch.object(dr, 'context', return_value=ctx) as context, \
                    patch.object(dr, 'reusable_cell') as reuse:
                reuse.side_effect = [None, None]
                self.assertFalse(dr.prepare(Mock(), {}, 'dsl', 'linux', root))
                self.assertIn('reused=false', output.read_text())
                reuse.side_effect = [{'id': 1}, {'id': 2}]
                self.assertTrue(dr.prepare(Mock(), {}, 'dsl', 'linux', root))
                reuse.side_effect = [{'id': 1}, None]
                with self.assertRaisesRegex(ValueError, 'Partial'):
                    dr.prepare(Mock(), {}, 'dsl', 'linux', root)
                context.return_value = {'environment': {'python': 'changed'}, 'dependencies': {}}
                with self.assertRaisesRegex(ValueError, 'changed'):
                    dr.recorder(Mock(), {}, 'dsl', 'linux', root)
