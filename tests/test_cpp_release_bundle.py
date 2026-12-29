import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
from cpp_release_bundle import put_cpp
from replay_fixture_transport import ARCHIVE_NAME, NATIVE_REPORTS


class NativeBundleTests(unittest.TestCase):
    def test_bundle(self):
        class Store:
            def put(self, name, archive):
                with zipfile.ZipFile(archive) as z:
                    return sorted(n for n in z.namelist() if not n.endswith('/'))
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            names = ['cpp-validation/reports/summary.json',
                     'cpp-validation/reports/marketforge-versions.json',
                     'cpp-validation/packages/runtime.zip',
                     'cpp-deps/vcpkg/buildtrees/foo/build.log']
            for name in names:
                path = root / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps({'success': True}))
            (root / 'secret.txt').write_text('excluded')
            with self.assertRaisesRegex(ValueError, 'Missing Common replay fixture archive'):
                put_cpp(Store(), 'native.zip', root)
            fixture = NATIVE_REPORTS / ARCHIVE_NAME
            (root / fixture).write_bytes(b'opaque test artifact')
            names.append(fixture.as_posix())
            self.assertEqual(put_cpp(Store(), 'native.zip', root), sorted(names))
            (root / names[2]).unlink()
            with self.assertRaisesRegex(ValueError, 'Missing native packages'):
                put_cpp(Store(), 'native.zip', root)
            (root / names[0]).write_text('{"success": false}')
            with self.assertRaisesRegex(ValueError, 'did not succeed'):
                put_cpp(Store(), 'native.zip', root)
