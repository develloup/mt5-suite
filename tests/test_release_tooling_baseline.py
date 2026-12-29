"""Release tooling may change; every original manifest field remains immutable."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import test_release as fixtures
import release_integration as integration

release=fixtures.release
mf=fixtures.mf

class ToolingBaselineTests(unittest.TestCase):
    def setup_case(self):
        manifest,candidate=fixtures.baseline()
        return manifest,candidate,fixtures.FakeGitHub(manifest,candidate)

    def test_changed_tooling_keeps_rc_and_every_module_and_dependency_pin(self):
        manifest,candidate,api=self.setup_case();before=copy.deepcopy(candidate)
        lock,info=release.prepare(api,'test/suite',manifest,'f'*40,'suite.json')
        self.assertEqual(lock['promotion']['tooling_commit'],'f'*40)
        self.assertEqual(lock['promotion']['source_suite_commit'],candidate['suite_commit'])
        self.assertEqual(lock['promotion']['candidate_digest'],mf.digest(candidate))
        self.assertEqual(lock['components'],candidate['components'])
        self.assertEqual(lock['dependencies'],candidate['dependencies'])
        self.assertEqual(info['tooling_commit'],'f'*40)
        self.assertEqual(api.candidate,before)
        receipt=json.loads(api.files['releases/v1.0.0.json'])
        self.assertEqual(receipt['candidate'],candidate)
        self.assertEqual(receipt['tooling_commit'],'f'*40)
        self.assertTrue(all('/git/tags' not in path for _,path,_ in api.writes))
        self.assertTrue(all(data['parents']==['f'*40] for _,path,data in api.writes if path.endswith('/git/commits')))

    def test_original_manifest_is_read_at_the_recorded_commit_not_at_head(self):
        manifest,candidate,api=self.setup_case()
        with patch.object(api,'get',wraps=api.get) as get:
            release.prepare(api,'test/suite',manifest,'f'*40,'suite.json')
        self.assertIn(f'repos/test/suite/contents/suite.json?ref={candidate["suite_commit"]}',[call.args[0] for call in get.call_args_list])

    def test_every_existing_manifest_leaf_is_compared(self):
        original,_,_=self.setup_case()
        def leaves(value,path=()):
            if isinstance(value,dict):
                for key,item in value.items():yield from leaves(item,(*path,key))
            elif isinstance(value,list):
                for index,item in enumerate(value):yield from leaves(item,(*path,index))
                if not value:yield path
            else:yield path
        paths=list(leaves(original));self.assertGreater(len(paths),50)
        for path in paths:
            manifest,candidate,api=self.setup_case();current=copy.deepcopy(manifest);parent=current
            for key in path[:-1]:parent=parent[key]
            old=parent[path[-1]]
            parent[path[-1]]=not old if isinstance(old,bool) else old+1 if isinstance(old,int) else 'changed' if isinstance(old,str) else ['changed'] if isinstance(old,list) else 'changed'
            with self.subTest(path=path),self.assertRaises(ValueError):
                release.prepare(api,'test/suite',current,'f'*40,'suite.json')
            self.assertFalse(api.writes)

    def test_valid_changes_report_the_exact_manifest_path(self):
        changes=[(('build','linux_runner'),'ubuntu-22.04'),
                 (('components','models_py','ref'),'another-branch'),
                 (('dependencies','lightgbm','commit'),'e'*40),
                 (('build','artifact_retention_days'),30)]
        for path,value in changes:
            manifest,candidate,api=self.setup_case();current=copy.deepcopy(manifest);parent=current
            for key in path[:-1]:parent=parent[key]
            parent[path[-1]]=value
            with self.subTest(path=path),self.assertRaisesRegex(ValueError,'Manifest differs.*'+'.'.join(path)):
                release.prepare(api,'test/suite',current,'f'*40,'suite.json')
            self.assertFalse(api.writes)

    def test_added_removed_unknown_fields_and_json_types_are_checked(self):
        for change in ('add','remove','nested','type'):
            manifest,candidate,api=self.setup_case()
            original=copy.deepcopy(manifest);original['custom']={'metadata':[True,1,'text']}
            candidate=mf.freeze(original,'a'*40,lambda *_:'b'*40)
            candidate['python_dependencies']=fixtures.baseline()[1]['python_dependencies']
            api=fixtures.FakeGitHub(original,candidate);current=copy.deepcopy(original)
            if change=='add':current['new_field']='value'
            elif change=='remove':del current['custom']
            elif change=='nested':current['custom']['metadata'][2]='other'
            else:current['custom']['metadata'][0]=1
            with self.subTest(change=change),self.assertRaisesRegex(ValueError,'Manifest differs'):
                release.prepare(api,'test/suite',current,'f'*40,'suite.json')
            self.assertFalse(api.writes)

    def test_original_explicit_sha_cannot_be_replaced_by_another_recorded_sha(self):
        manifest,_,_=self.setup_case();manifest['components']['models_py'].pop('ref')
        manifest['components']['models_py']['commit']='d'*40
        candidate=mf.freeze(manifest,'a'*40,lambda *_:'b'*40)
        candidate['python_dependencies']=fixtures.baseline()[1]['python_dependencies']
        candidate['components']['models_py']['commit']='e'*40
        api=fixtures.FakeGitHub(manifest,candidate)
        with self.assertRaisesRegex(ValueError,'explicitly pinned module SHA'):
            release.prepare(api,'test/suite',manifest,'f'*40,'suite.json')
        self.assertFalse(api.writes)

    def test_explicit_pins_are_preserved_without_resolving_source_refs_again(self):
        manifest,_,_=self.setup_case()
        for index,entry in enumerate(manifest['components'].values()):
            entry.pop('ref',None);entry['commit']=format(index+64,'040x')
        for index, entry in enumerate(manifest['dsl_sources'].values()):
            entry.pop('ref', None); entry['commit']=format(index+80,'040x')
        candidate=mf.freeze(manifest,'a'*40,lambda *_:self.fail('Explicit pins must not be resolved'))
        candidate['python_dependencies']=fixtures.baseline()[1]['python_dependencies']
        api=fixtures.FakeGitHub(manifest,candidate)
        with patch.object(api,'get',wraps=api.get) as get:
            lock,_=release.prepare(api,'test/suite',manifest,'f'*40,'suite.json')
        self.assertEqual(lock['components'],candidate['components'])
        for call in get.call_args_list:
            if '/'.join(call.args[0].split('/')[1:3]) in api.module_repos:
                self.assertNotIn('/git/ref/heads/',call.args[0])

    def test_recorded_lock_configuration_must_match_the_original_manifest(self):
        manifest,candidate,_=self.setup_case();candidate['build']['artifact_retention_days']=29
        api=fixtures.FakeGitHub(manifest,candidate)
        with self.assertRaisesRegex(ValueError,'RC lock differs'):
            release.prepare(api,'test/suite',manifest,'f'*40,'suite.json')
        self.assertFalse(api.writes)

    def test_missing_original_manifest_does_not_allow_a_fallback_to_current(self):
        manifest,candidate,api=self.setup_case();get=api.get
        def unavailable(path,**kwargs):
            if path==f'repos/test/suite/contents/suite.json?ref={candidate["suite_commit"]}':raise RuntimeError('HTTP 404: original manifest missing')
            return get(path,**kwargs)
        with patch.object(api,'get',side_effect=unavailable),self.assertRaisesRegex(RuntimeError,'original manifest missing'):
            release.prepare(api,'test/suite',manifest,'f'*40,'suite.json')
        self.assertFalse(api.writes)

    def test_old_unpublished_branch_is_preserved_and_new_tooling_has_a_new_branch(self):
        manifest,candidate,api=self.setup_case()
        old=release.stable_manifest(candidate,'suite.json');old_branch=old['promotion']['branch']
        old_files={'suite.json':json.dumps(old),'releases/v1.0.0.json':json.dumps({'version':'v1.0.0','candidate':candidate})}
        api.branches[old_branch]='e'*40;api.snapshots['e'*40]=copy.deepcopy(old_files)
        lock,info=release.prepare(api,'test/suite',manifest,'f'*40,'suite.json')
        self.assertNotEqual(info['branch'],old_branch)
        self.assertEqual(api.branches[old_branch],'e'*40)
        self.assertEqual(api.snapshots['e'*40],old_files)
        self.assertEqual(api.branches[info['branch']],lock['suite_commit'])
        self.assertTrue(all(method=='POST' for method,_,_ in api.writes))
        writes=copy.deepcopy(api.writes)
        repeated,again=release.prepare(api,'test/suite',manifest,'f'*40,'suite.json')
        self.assertEqual(repeated,lock);self.assertEqual(again,info);self.assertEqual(api.writes,writes)

    def test_published_release_can_be_verified_from_newer_tooling_without_writes(self):
        manifest,_,api=self.setup_case()
        lock,_=release.prepare(api,'test/suite',manifest,'a'*40,'suite.json')
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'assets';fixtures.ReleaseTests.assets(self,output,lock)
            release.publish(api,'test/suite',lock,output,'notes')
            writes=copy.deepcopy(api.writes)
            repeated,info=release.prepare(api,'test/suite',manifest,'f'*40,'suite.json')
            self.assertEqual(repeated,lock);self.assertTrue(info['already_published'])
            self.assertEqual(api.writes,writes)

    def test_legacy_published_receipt_without_tooling_field_remains_verifiable(self):
        manifest,candidate,api=self.setup_case()
        old=release.stable_manifest(candidate,'suite.json')
        api.snapshots['e'*40]={'suite.json':json.dumps(old),'releases/v1.0.0.json':json.dumps({'version':'v1.0.0','candidate':candidate})}
        lock=mf.freeze(old,'e'*40,lambda *_:self.fail('Legacy release must pin its sources'))
        with tempfile.TemporaryDirectory() as tmp:
            output=Path(tmp)/'assets';fixtures.ReleaseTests.assets(self,output,lock)
            release.publish(api,'test/suite',lock,output,'notes')
            writes=copy.deepcopy(api.writes)
            repeated,info=release.prepare(api,'test/suite',manifest,'f'*40,'suite.json')
            self.assertEqual(repeated,lock);self.assertTrue(info['already_published'])
            self.assertEqual(api.writes,writes)

    def test_existing_stable_tag_is_never_moved_to_new_tooling(self):
        manifest,_,api=self.setup_case();lock,_=release.prepare(api,'test/suite',manifest,'a'*40,'suite.json')
        api.tag=True;api.tag_target=lock['suite_commit'];writes=copy.deepcopy(api.writes)
        with self.assertRaisesRegex(ValueError,'will not be moved'):
            release.prepare(api,'test/suite',manifest,'f'*40,'suite.json')
        self.assertEqual(api.writes,writes)

    def test_rebuild_verification_accepts_recorded_tooling_but_rejects_forged_provenance(self):
        for qualified in (False, True):
            with self.subTest(component_qualification=qualified), tempfile.TemporaryDirectory() as tmp:
                candidate,lock,bundle=integration.bundle_fixture(Path(tmp),tooling_commit='f'*40,
                                                               qualified=qualified)
                self.assertEqual(mf.component_tests.enabled(lock), qualified)
                release.verify_build(candidate,lock,bundle)
                forged=copy.deepcopy(lock);forged['promotion']['tooling_commit']='e'*40
                with self.assertRaisesRegex(ValueError,'deviated from the promoted RC'):
                    release.verify_build(candidate,forged,bundle)
                if qualified:
                    # Even a recomputed outer inventory cannot substitute for
                    # the component qualification receipts from the build cells.
                    report=next(bundle.rglob('common-tests.xml'))
                    report.unlink()
                    hashes=mf.read(bundle/'SHA256SUMS.json')
                    del hashes[report.relative_to(bundle).as_posix()]
                    mf.write(bundle/'SHA256SUMS.json',hashes)
                    with self.assertRaisesRegex(ValueError,'Missing component test report'):
                        release.verify_build(candidate,lock,bundle)

if __name__=='__main__':unittest.main()
