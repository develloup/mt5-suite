from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
import prepare_stable_draft as draft
import publish_stable_draft as publisher
from test_release import baseline, FakeGitHub


class StableDraftTests(unittest.TestCase):
    def test_pinned_lock_transfer(self):
        lock = {'version': 'v1.2.3', 'suite_commit': 'a'*40, 'promotion': {'candidate': 'v1.2.3-rc1'}}
        store = Mock(release_id=42)
        create = Mock(return_value=store)
        with patch.object(draft.mf, 'read', return_value=lock), patch.object(draft.mf, 'validate', return_value=lock), patch.object(draft, 'put_lock', return_value='sha256:'+'b'*64) as put:
            self.assertEqual(draft.prepare('owner/repo', Path('lock.json'), create), (42, 'sha256:'+'b'*64))
            create.assert_called_once_with('owner/repo', 'v1.2.3', 'a'*40)
            put.assert_called_once_with(store, Path('lock.json'))
            lock.pop('promotion')
            with self.assertRaises(ValueError):
                draft.prepare('owner/repo', Path('lock.json'), create)
            self.assertEqual(create.call_count, 1)

    def test_workflow_routes(self):
        release = (ROOT / '.github/workflows/release-suite.yml').read_text()
        build = (ROOT / '.github/workflows/build-suite.yml').read_text()
        self.assertIn('stable_release_id: ${{ needs.prepare.outputs.release_id }}', release)
        self.assertNotIn('actions/upload-artifact', release)
        self.assertIn("&& inputs.stable_release_id == ''", build)
        self.assertIn('MF_LOCK_ASSET_DIGEST: ${{ inputs.stable_lock_digest }}', build)


    def test_stable_contract_tests_use_tooling_not_promoted_manifest(self):
        build = (ROOT / '.github/workflows/build-suite.yml').read_text()
        contracts = build.split('  suite-contracts:\n', 1)[1].split('  preflight:\n', 1)[0]
        self.assertIn(
            "source_commit: ${{ (inputs.stable_release_id != '' && github.sha) || inputs.source_commit || github.sha }}",
            contracts,
        )
        config = build.split('  config:\n', 1)[1].split('  suite-contracts:\n', 1)[0]
        self.assertIn('source_commit: ${{ inputs.source_commit || github.sha }}', config)
        draft_job = build.split('  draft:\n', 1)[1].split('  python-release:\n', 1)[0]
        self.assertIn('ref: ${{ inputs.source_commit || github.sha }}', draft_job)
        self.assertIn('MF_LOCK_ASSET_DIGEST: ${{ inputs.stable_lock_digest }}', draft_job)


    def test_stable_installer_fixtures_run_only_on_tooling_manifest(self):
        build = (ROOT / '.github/workflows/build-suite.yml').read_text()
        preflight = (ROOT / '.github/workflows/suite-preflight.yml').read_text()
        self.assertIn('run: python -I -m unittest discover -s tests -p installer_integration.py -v', preflight)
        self.assertIn('needs: [config, preflight, suite-contracts]', build)
        packages = build.split('  packages-release:\n', 1)[1].split('  verify-release:\n', 1)[0]
        self.assertIn('needs: [draft, python-release, cpp-release]', packages)
        self.assertIn(
            "if: steps.resume.outputs.reused != 'true' && runner.os == 'Windows' && inputs.stable_release_id == ''\n"
            '        run: python -I -m unittest discover -s tests -p installer_integration.py -v',
            packages,
        )
        self.assertIn(
            'run: python -I tools/release_diagnostics.py capture failure-reports/package.log '
            'python -I tools/package_suite.py --native package-input/native',
            packages,
        )
        verify = build.split('  verify-release:\n', 1)[1].split('  assemble-release:\n', 1)[0]
        self.assertIn('needs: [draft, packages-release]', verify)
        self.assertIn(
            'run: python -I tools/release_diagnostics.py capture failure-reports/verify.log '
            'python -X utf8 -I tools/check_installation.py --execute',
            verify,
        )


    def test_recovery_uses_existing_draft_and_explicit_digests(self):
        api=Mock()
        api.get.return_value={'id':42,'draft':True,'prerelease':False,
                              'tag_name':'v1.1.0','target_commitish':'a'*40}
        lock_digest='sha256:'+'b'*64
        evidence_digest='sha256:'+'c'*64
        with patch.object(publisher,'publish') as publish:
            publisher.publish_existing(api,'test/suite',42,lock_digest,evidence_digest,'suite.json')
            store, digest, used_api = publish.call_args.args
            self.assertEqual((store.release_id,store.commit,store.version),(42,'a'*40,'v1.1.0'))
            self.assertEqual(digest,lock_digest)
            self.assertIs(used_api,api)
            self.assertEqual(publish.call_args.kwargs,{'recovery_manifest':'suite.json','evidence_digest':evidence_digest})
            for invalid in ('','bad'):
                with self.assertRaisesRegex(ValueError,'digest'):
                    publisher.publish_existing(api,'test/suite',42,lock_digest,invalid,'suite.json')
            api.get.return_value['draft']=False
            with self.assertRaisesRegex(ValueError,'unpublished stable draft'):
                publisher.publish_existing(api,'test/suite',42,lock_digest,evidence_digest,'suite.json')
            publish.assert_called_once()

    def test_recovery_pins_approval_and_original_promotion(self):
        manifest,candidate=baseline()
        api=FakeGitHub(manifest,candidate)
        lock,_=publisher.rs.prepare(api,'test/suite',manifest,'a'*40,'suite.json')
        approval={'schema':1,'repository':'test/suite','version':candidate['version'],
                  'suite_commit':candidate['suite_commit'],'candidate_digest':publisher.mf.digest(candidate)}
        get=publisher.rs.contents
        def contents(api,repository,path,ref,**kwargs):
            if path.startswith('approvals/'):return approval
            return get(api,repository,path,ref,**kwargs)
        with patch.object(publisher.mf,'read',return_value=manifest), patch.object(publisher.rs,'contents',side_effect=contents):
            publisher.verify_recovery_baseline(api,'test/suite',lock,candidate,'suite.json')
            approval['candidate_digest']='bad'
            with self.assertRaisesRegex(ValueError,'approval receipt'):
                publisher.verify_recovery_baseline(api,'test/suite',lock,candidate,'suite.json')
            approval['candidate_digest']=publisher.mf.digest(candidate)
            lock['promotion']['candidate_digest']='bad'
            with self.assertRaisesRegex(ValueError,'pinned promotion recipe'):
                publisher.verify_recovery_baseline(api,'test/suite',lock,candidate,'suite.json')

    def test_publication_recovery_does_not_run_prepare_or_build(self):
        release=(ROOT / '.github/workflows/release-suite.yml').read_text()
        prepare=release.split('  prepare:\n',1)[1].split('  build:\n',1)[0]
        self.assertIn('!inputs.resume_stable_release_id && !inputs.resume_stable_lock_digest && !inputs.resume_stable_evidence_digest',prepare)
        build=release.split('  build:\n',1)[1].split('  publish-release-backend:\n',1)[0]
        self.assertIn('needs: prepare',build)
        recovery=release.split('  publish-existing-stable-draft:\n',1)[1]
        self.assertIn('needs: config',recovery)
        self.assertIn('ref: ${{ github.sha }}',recovery)
        self.assertIn('tools/publish_stable_draft.py --publish-existing',recovery)
        self.assertNotIn('tools/prepare_stable_draft.py',recovery)
