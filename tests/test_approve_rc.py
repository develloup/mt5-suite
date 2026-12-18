import sys
from pathlib import Path
import unittest
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'tools'))
import approve_rc as a


class ApprovalTests(unittest.TestCase):
    def test_draft_and_wrong_tag_rejected(self):
        store = Mock()
        record = Mock()
        digest = 'sha256:' + 'a'*64
        store.check_release.return_value = {'draft': True}
        with self.assertRaises(ValueError):
            a.approve(store, {}, digest, record=record)
        store.check_release.return_value = {'draft': False}
        store.api.request.return_value = {'object': {'type': 'commit', 'sha': 'wrong'}}
        with self.assertRaises(ValueError):
            a.approve(store, {}, digest, record=record)
        record.assert_not_called()

    def test_record_only_after_evidence_validation(self):
        store = Mock(commit='a'*40, repository='owner/repo', version='v1.1.0-rc1')
        store.check_release.return_value = {'draft': False}
        store.api.request.return_value = {'object': {'type': 'commit', 'sha': store.commit}}
        digest = 'sha256:' + 'b'*64
        store.assets.return_value = {a.ASSET: {'digest': digest}, a.EVIDENCE: {'digest': digest}}
        lock = {'version': store.version}
        record = Mock()
        with patch.object(a, 'get_lock'), patch.object(a, 'validate_lock', return_value=lock), \
             patch.object(a, 'verify_rc_configuration'), patch.object(a, 'stable_manifest'), \
             patch.object(a.mf, 'read', return_value={'cell': {'pkg': '1'}}), \
             patch.object(a, 'snapshot', return_value={'asset': 1}), \
             patch.object(a, 'validate_evidence') as validate:
            validate.side_effect = ValueError('bad evidence')
            with self.assertRaises(ValueError):
                a.approve(store, {}, digest, record=record)
            record.assert_not_called()
            def valid(*args, **kwargs):
                self.assertTrue(kwargs['published'])
                kwargs['evidence_reader'](Path('.'))
                return {'asset': 1}
            validate.side_effect = valid
            a.approve(store, {}, digest, record=record)
            record.assert_called_once_with(lock, store.repository, {'cell': {'pkg': '1'}}, None)

    def test_receipt_is_create_only_and_checked(self):
        api = Mock()
        candidate = {'version': 'v1.1.0-rc1'}
        receipt = {'version': candidate['version'], 'candidate_digest': a.mf.digest(candidate)}
        with patch.object(a, 'contents', side_effect=[candidate, None, receipt]):
            a.record_receipt(api, 'owner/repo', receipt)
        api.request.assert_called_once()
        self.assertEqual(api.request.call_args.args[2], 'PUT')
        api.reset_mock()
        with patch.object(a, 'contents', side_effect=[candidate, receipt]):
            a.record_receipt(api, 'owner/repo', receipt)
        api.request.assert_not_called()
        with patch.object(a, 'contents', side_effect=[candidate, {'different': True}]):
            with self.assertRaises(ValueError):
                a.record_receipt(api, 'owner/repo', receipt)
        api.request.assert_not_called()
