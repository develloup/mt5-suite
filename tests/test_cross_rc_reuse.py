import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from cross_rc_reuse import import_wheels


class CrossRCReuseTests(unittest.TestCase):
    def test_missing_and_wrong_cycle(self):
        source = Mock(version='v1.1.0-rc2', repository='owner/repo', release_id=2)
        target = Mock(version='v1.1.0-rc3', repository='owner/repo', release_id=3)
        source.assets.return_value = {}
        with tempfile.TemporaryDirectory() as tmp:
            destination = Path(tmp) / 'wheels'
            self.assertEqual(import_wheels(source, target, 'missing.zip', destination)['wheels'], {})
            source.get.assert_not_called()
            target.version = 'v1.2.0-rc1'
            with self.assertRaisesRegex(ValueError, 'same release cycle'):
                import_wheels(source, target, 'missing.zip', destination)
