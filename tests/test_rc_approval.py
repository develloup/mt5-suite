import copy
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('rc_approval', ROOT / 'tools/rc_approval.py')
rc = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rc)


class ApprovalTests(unittest.TestCase):
    def test_run_identity(self):
        run = dict(id=42, status='completed', conclusion='success', event='workflow_dispatch',
                   path='.github/workflows/build-suite.yml', repository={'full_name': 'owner/suite'},
                   head_branch='main', head_sha='a'*40)
        rc.validate_run(run, 'owner/suite', 'main', 'a'*40, '42')
        for field, value in [('conclusion', 'failure'), ('head_sha', 'b'*40), ('head_branch', 'other'),
                             ('event', 'push'), ('path', 'other'), ('id', 43), ('repository', {})]:
            with self.subTest(field=field), self.assertRaises(ValueError):
                rc.validate_run(dict(run, **{field: value}), 'owner/suite', 'main', 'a'*40, '42')

    def test_lock_and_dependency_identity(self):
        lock = rc.mf.freeze(json.loads((ROOT/'suite.json').read_text()), 'a'*40, lambda repo, ref: 'b'*40)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); approved = root/'approved'; approved.mkdir(); bundle = root/'bundle'; bundle.mkdir()
            def write(path, value):
                path.write_text(json.dumps(value), encoding='utf-8')
            write(root/'lock.json', lock); write(approved/'suite.lock.json', lock)
            write(approved/'summary.json', dict(success=True, version=lock['version'], lock_digest=rc.mf.digest(lock)))
            for name in ('python-dependencies.json', 'native-backend-provenance.json'):
                write(approved/name, {'test': '1'}); write(bundle/name, {'test': '1'})
            rc.compare(approved, root/'lock.json', bundle)
            for name in ('python-dependencies.json', 'native-backend-provenance.json'):
                write(bundle/name, {'test': '2'})
                with self.assertRaisesRegex(ValueError, 'differs from approved trial'):
                    rc.compare(approved, root/'lock.json', bundle)
                write(bundle/name, {'test': '1'})
            changed = copy.deepcopy(lock); changed['components']['common_py']['commit'] = 'c'*40
            write(root/'lock.json', changed)
            with self.assertRaisesRegex(ValueError, 'Source lock differs'):
                rc.compare(approved, root/'lock.json')
