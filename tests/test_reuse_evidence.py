import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from validate_python_suite import reuse_evidence, wheel_digest
from build_cpp_suite import compiler_cache_stats


class ReuseEvidenceTests(unittest.TestCase):
    def test_matching_bytes_not_just_filename(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / 'reuse-wheels'
            resolved = Path(tmp) / 'resolved'
            source.mkdir()
            resolved.mkdir()
            for name in ('a.whl', 'b.whl', 'c.whl'):
                (source / name).write_bytes(b'original')
            (resolved / 'a.whl').write_bytes(b'original')
            (resolved / 'b.whl').write_bytes(b'different')
            source.with_suffix('.json').write_text(json.dumps({'wheels': {
                p.name: wheel_digest(p) for p in source.iterdir()}}))
            evidence = reuse_evidence(source, resolved)
            self.assertEqual(evidence['offered_count'], 3)
            self.assertEqual(evidence['matched_count'], 1)
            self.assertEqual(evidence['matched_bytes'], 8)
            self.assertEqual(set(evidence['matched_wheels']), {'a.whl'})
            (source / 'a.whl').write_bytes(b'tampered')
            with self.assertRaisesRegex(ValueError, 'inventory differs'):
                reuse_evidence(source, resolved)

    @patch('build_cpp_suite.subprocess.run')
    def test_cache_stats(self, run):
        run.return_value = Mock(stdout='direct_cache_hit 12\ncache_miss 3\n')
        self.assertEqual(compiler_cache_stats()['counters']['direct_cache_hit'], 12)
        run.side_effect = OSError('missing')
        self.assertEqual(compiler_cache_stats()['status'], 'unavailable')
