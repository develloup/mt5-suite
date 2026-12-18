import sys
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from prepare_rc_draft import prepare


class PrepareDraftTests(unittest.TestCase):
    def setUp(self):
        self.sha = 'a' * 40
        self.env = dict(GITHUB_EVENT_NAME='workflow_dispatch', MF_DEFAULT_BRANCH='main',
                        GITHUB_REF='refs/heads/main', MF_RECORD_CANDIDATE='false',
                        GITHUB_SHA=self.sha, GITHUB_REPOSITORY='owner/suite')
        self.create = Mock(return_value=SimpleNamespace(release_id=42))

    def test_create(self):
        self.assertEqual(prepare(self.env, ROOT, self.create, self.sha), 42)
        self.create.assert_called_once_with('owner/suite', __import__('json').loads((ROOT / 'suite.json').read_text())['version'], self.sha)

    def test_reject_unsafe_inputs(self):
        for key, value in [('GITHUB_REF', 'refs/heads/feature'),
                           ('GITHUB_EVENT_NAME', 'push'), ('MF_RECORD_CANDIDATE', 'true'),
                           ('MF_MANIFEST', '../suite.json'), ('GITHUB_SHA', 'bad')]:
            with self.subTest(key=key), self.assertRaises(ValueError):
                prepare(dict(self.env, **{key: value}), ROOT, self.create, self.sha)
        with self.assertRaises(ValueError):
            prepare(self.env, ROOT, self.create, 'b' * 40)
        self.create.assert_not_called()

    def test_workflow_gates_build(self):
        workflow = (ROOT / '.github/workflows/build-suite.yml').read_text()
        self.assertIn("if: inputs.artifact_backend == 'github-release'", workflow)
        self.assertIn("if: inputs.artifact_backend != 'github-release'", workflow)
        self.assertIn('default: github-actions', workflow)
        self.assertIn('run: python -I tools/prepare_rc_draft.py', workflow)
