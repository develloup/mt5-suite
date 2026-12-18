import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from cell_provenance import write_record, verify_record


class CellProvenanceTests(unittest.TestCase):
    def test_inventory_and_identity(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / 'output').write_bytes(b'payload')
            args = dict(lock={'suite_commit': 'a'*40}, cell='cpp-linux',
                        environment={'compiler': 'gcc 15'}, dependencies={})
            record = write_record(root, **args)
            self.assertEqual(record, verify_record(root, **args))
            for change in (dict(cell='cpp-windows'), dict(environment={'compiler': 'gcc 16'}),
                           dict(lock={'suite_commit': 'b'*40}),
                           dict(dependencies={'lock': 'sha256:'+'c'*64})):
                with self.assertRaises(ValueError):
                    verify_record(root, **dict(args, **change))
            (root / 'extra').write_bytes(b'extra')
            with self.assertRaises(ValueError):
                verify_record(root, **args)
            (root / 'extra').unlink()
            (root / 'output').write_bytes(b'changed')
            with self.assertRaises(ValueError):
                verify_record(root, **args)
