from component_metadata_fixture import freeze_with_runtime
import base64
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import marketforge as mf
from release_lock import ASSET, get_lock, put_lock


class ReleaseLockTests(unittest.TestCase):
    def test_transfer_and_identity(self):
        commit = 'a' * 40
        manifest=mf.read(ROOT / 'suite.json')
        lock = freeze_with_runtime(mf, manifest, commit, lambda *_: 'b' * 40)
        store = Mock(version=lock['version'], commit=commit)
        version=lock['build']['dukascopy_node']
        record=mf.load_tool('dukascopy_runtime').make_record({'lockfileVersion':3,'packages':{
            '':{'dependencies':{'dukascopy-node':version}},'node_modules/dukascopy-node':{
                'version':version,'resolved':'https://registry.npmjs.org/fixture.tgz',
                'integrity':'sha512-'+base64.b64encode(b'a'*64).decode()}}},version)
        digest = 'sha256:' + 'c' * 64
        store.put.return_value = {'digest': digest}
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'lock.json'
            path.write_text(json.dumps(lock))
            with self.assertRaisesRegex(ValueError,'Missing frozen Dukascopy lock'):
                put_lock(store,path)
            # Read-only older-RC wheel reuse remains possible; normal restore does not.
            store.get.side_effect=lambda name,target,checksum:target.write_text(json.dumps(lock))
            get_lock(store,path,digest,require_dukascopy=False)
            with self.assertRaisesRegex(ValueError,'Missing frozen Dukascopy lock'):
                get_lock(store,path,digest)
            lock['dukascopy_lock']=record
            path.write_text(json.dumps(lock))
            self.assertEqual(put_lock(store, path), digest)
            store.put.assert_called_once_with(ASSET, path)
            store.get.side_effect = lambda name, target, checksum: target.write_text(json.dumps(lock))
            get_lock(store, path, digest)
            self.assertEqual(mf.read(path), lock)
            self.assertEqual(store.get.call_args.args[2], digest)
            store.commit = 'd' * 40
            with self.assertRaises(ValueError):
                get_lock(store, path, digest)
            self.assertEqual(mf.read(path), lock)
            with self.assertRaises(ValueError):
                put_lock(store, path)
            self.assertEqual(store.put.call_count, 1)

    def test_workflow_keeps_compilation_gated(self):
        workflow = (ROOT / '.github/workflows/build-suite.yml').read_text()
        self.assertIn('run: python -I tools/release_lock.py put', workflow)
        self.assertIn('lock_asset_digest: ${{ steps.store_lock.outputs.lock_asset_digest }}', workflow)
        self.assertNotIn('actions/download-artifact', workflow)
