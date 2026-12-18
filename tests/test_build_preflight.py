import sys
from pathlib import Path
import unittest
from unittest.mock import Mock, patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import build_preflight as preflight
import publish_stable_draft as publication


class PreflightTests(unittest.TestCase):
    def test_release_does_not_query_actions_storage(self):
        api = Mock()
        preflight.check('owner/repo', 'github-release', api)
        self.assertEqual(api.request.call_count, 2)
        self.assertNotIn('actions', str(api.request.call_args_list))

    def test_unknown_backend_and_api_failure(self):
        api = Mock()
        with self.assertRaises(ValueError):
            preflight.check('owner/repo', 'unknown', api)
        api.request.assert_not_called()
        api.request.side_effect = RuntimeError('403')
        with self.assertRaises(RuntimeError):
            preflight.check('owner/repo', 'github-release', api)

    def test_cleanup_refuses_draft_or_failed_verification(self):
        api = Mock()
        lock = {'version': 'v1.2.3'}
        with self.assertRaises(ValueError):
            publication.cleanup(api, 'owner/repo', lock, {'draft': True})
        with patch.object(publication.rs, 'verify_published', side_effect=ValueError('bad assets')):
            with self.assertRaises(ValueError):
                publication.cleanup(api, 'owner/repo', lock, {'draft': False, 'tag_name': lock['version']})
        api.request.assert_not_called()

    def test_cleanup_only_managed_published_rc_and_recheck(self):
        api = Mock()
        repo = 'owner/repo'
        commit = 'a' * 40
        lock = {'version': 'v1.2.3', 'suite_commit': commit,
                'promotion': {'candidate': 'v1.2.3-rc1', 'manifest': 'suite.json'}}
        candidate = {'version': 'v1.2.3-rc1'}
        row = {'id': 42, 'tag_name': candidate['version'], 'draft': False,
               'prerelease': True, 'target_commitish': commit,
               'body': publication.ReleaseArtifactStore(repo, 42, candidate['version'], commit).marker}
        other = dict(row, id=43, draft=True)
        stable = {'draft': False, 'tag_name': lock['version']}
        with patch.object(publication.rs, 'verify_published'), \
             patch.object(publication.rs, 'peel_tag', return_value=commit), \
             patch.object(publication.rs, 'contents', return_value={'candidate': candidate}), \
             patch.object(publication.rs, 'stable_manifest', return_value={k:v for k,v in lock.items() if k != 'suite_commit'}):
            api.get.side_effect = [[row, other], dict(row, download_count=2)]
            publication.cleanup(api, repo, lock, stable)
            api.request.assert_called_once_with('repos/owner/repo/releases/42', method='DELETE')
            api.reset_mock()
            api.get.side_effect = [[row], dict(row, draft=True)]
            with self.assertRaises(ValueError):
                publication.cleanup(api, repo, lock, stable)
            api.request.assert_not_called()

    def test_opt_in_draft_cleanup_is_cycle_scoped_and_rechecked(self):
        api = Mock()
        repo = 'owner/repo'
        commit = 'a' * 40
        lock = {'version': 'v1.2.3', 'suite_commit': commit,
                'promotion': {'candidate': 'v1.2.3-rc3', 'manifest': 'suite.json'}}
        candidate = {'version': 'v1.2.3-rc3'}
        def draft(id, version):
            return {'id': id, 'tag_name': version, 'draft': True, 'prerelease': True,
                    'target_commitish': commit,
                    'body': publication.ReleaseArtifactStore(repo, id, version, commit).marker}
        row = draft(42, 'v1.2.3-rc1')
        tagged = draft(43, 'v1.2.3-rc2')
        foreign = dict(draft(44, 'v1.2.3-rc4'), body='manual')
        other = draft(45, 'v1.2.4-rc1')
        stable = {'draft': False, 'tag_name': lock['version']}
        with patch.object(publication.rs, 'verify_published'), \
             patch.object(publication.rs, 'peel_tag', side_effect=lambda a, r, v: commit if v in (lock['version'], tagged['tag_name']) else None), \
             patch.object(publication.rs, 'contents', return_value={'candidate': candidate}), \
             patch.object(publication.rs, 'stable_manifest', return_value={k:v for k,v in lock.items() if k != 'suite_commit'}):
            api.get.side_effect = [[row, tagged, foreign, other], row]
            publication.cleanup(api, repo, lock, stable, include_drafts=True)
            api.request.assert_called_once_with('repos/owner/repo/releases/42', method='DELETE')
            api.reset_mock()
            api.get.side_effect = [[row], dict(row, draft=False)]
            with self.assertRaises(ValueError):
                publication.cleanup(api, repo, lock, stable, include_drafts=True)
            api.request.assert_not_called()
