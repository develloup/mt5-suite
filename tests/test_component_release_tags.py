"""Stable-only, resumable module tagging; no GitHub credentials/network used."""
import copy
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import test_release as fixtures

FakeGitHub=fixtures.FakeGitHub
baseline=fixtures.baseline
release=fixtures.release
mf=fixtures.mf

class ComponentReleaseTagTests(unittest.TestCase):
    prepared=fixtures.ReleaseTests.prepared
    assets=fixtures.ReleaseTests.assets

    def test_promotion_and_rc_do_not_create_component_tags(self):
        api,candidate,lock,_=self.prepared()
        self.assertFalse(api.module_refs)
        self.assertFalse(api.module_objects)
        before=copy.deepcopy(api.writes)
        with self.assertRaisesRegex(ValueError,'only allowed for a stable release'):
            release.tag_components(api,'test/suite',candidate)
        self.assertEqual(api.writes,before)

    def test_every_module_uses_its_exact_sha_and_the_same_stable_tag(self):
        manifest,candidate=baseline()
        for index,entry in enumerate(candidate['components'].values()):entry['commit']=format(index+16,'040x')
        api=FakeGitHub(manifest,candidate)
        lock,_=release.prepare(api,'test/suite',manifest,'a'*40,'suite.json')
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'assets';self.assets(root,lock)
            release.publish(api,'test/suite',lock,root,'notes')
        expected={entry['repository']:entry['commit'] for entry in lock['components'].values()}
        self.assertEqual({repo for repo,tag in api.module_refs},set(expected))
        for repo,sha in expected.items():
            self.assertEqual(release.peel_tag(api,repo,'v1.0.0'),sha)
        for method,path,payload in api.writes:
            repo='/'.join(path.split('/')[1:3])
            if repo in expected and path.endswith('/git/tags'):
                self.assertEqual(payload['tag'],'v1.0.0')
                self.assertEqual(payload['object'],expected[repo])
                self.assertEqual(payload['type'],'commit')
                self.assertIn(mf.digest(lock),payload['message'])
                self.assertIn('test/suite@'+lock['suite_commit'],payload['message'])
        self.assertFalse(api.release['draft'])
        self.assertFalse(any(dep['repository'] in path for _,path,_ in api.writes for dep in lock['dependencies'].values()))

    def test_existing_component_conflict_stops_before_expensive_build_preparation(self):
        manifest,candidate=baseline();api=FakeGitHub(manifest,candidate)
        repo=list(candidate['components'].values())[-1]['repository']
        api.module_refs[(repo,'v1.0.0')]={'object':{'sha':'f'*40,'type':'commit'}}
        with self.assertRaisesRegex(ValueError,'component tag points to another commit'):
            release.prepare(api,'test/suite',manifest,'a'*40,'suite.json')
        self.assertFalse(api.writes)

    def test_existing_component_conflict_at_publish_does_not_write_any_tag(self):
        api,_,lock,_=self.prepared()
        repo=list(lock['components'].values())[-1]['repository']
        api.module_refs[(repo,'v1.0.0')]={'object':{'sha':'f'*40,'type':'commit'}}
        before=copy.deepcopy(api.writes);refs=copy.deepcopy(api.module_refs)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'assets';self.assets(root,lock)
            with self.assertRaisesRegex(ValueError,'will not be moved'):
                release.publish(api,'test/suite',lock,root,'notes')
        self.assertEqual(api.writes,before);self.assertEqual(api.module_refs,refs)
        self.assertFalse(api.tag);self.assertIsNone(api.release)

    def test_partial_module_tagging_resumes_without_moving_existing_refs(self):
        api,_,lock,_=self.prepared();api.fail_module_after=2
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'assets';self.assets(root,lock)
            with self.assertRaisesRegex(RuntimeError,'interrupted component tagging'):
                release.publish(api,'test/suite',lock,root,'notes')
            self.assertTrue(api.release['draft']);self.assertEqual(len(api.module_refs),2)
            existing=copy.deepcopy(api.module_refs);uploaded=list(api.uploads)
            release.publish(api,'test/suite',lock,root,'notes')
            self.assertFalse(api.release['draft']);self.assertEqual(api.uploads,uploaded)
            for key,ref in existing.items():self.assertEqual(api.module_refs[key],ref)
            self.assertEqual(len(api.module_refs),len(lock['components']))
            component_refs=[path for _,path,_ in api.writes if path.endswith('/git/refs') and '/'.join(path.split('/')[1:3]) in api.module_repos]
            self.assertEqual(len(component_refs),len(set(component_refs)))
            writes=copy.deepcopy(api.writes)
            release.publish(api,'test/suite',lock,root,'notes')
            self.assertEqual(api.writes,writes)

    def test_matching_existing_lightweight_tag_is_preserved(self):
        api,_,lock,_=self.prepared();entry=next(iter(lock['components'].values()))
        key=(entry['repository'],lock['version']);ref={'object':{'sha':entry['commit'],'type':'commit'}}
        api.module_refs[key]=copy.deepcopy(ref)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'assets';self.assets(root,lock)
            release.publish(api,'test/suite',lock,root,'notes')
        self.assertEqual(api.module_refs[key],ref)
        self.assertFalse(any(path==f'repos/{entry["repository"]}/git/tags' for _,path,_ in api.writes))

    def test_missing_or_changed_tag_on_published_release_is_not_repaired_silently(self):
        for state in ('missing','changed'):
            api,_,lock,_=self.prepared()
            with self.subTest(state=state),tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp)/'assets';self.assets(root,lock)
                release.publish(api,'test/suite',lock,root,'notes')
                key=next(iter(api.module_refs))
                if state=='missing':api.module_refs.pop(key)
                else:api.module_refs[key]={'object':{'sha':'f'*40,'type':'commit'}}
                writes=copy.deepcopy(api.writes)
                with self.assertRaisesRegex(ValueError,'component tag'):
                    release.publish(api,'test/suite',lock,root,'notes')
                self.assertEqual(api.writes,writes)

    def test_failed_upload_never_creates_module_tags(self):
        api,_,lock,_=self.prepared();api.fail_after=1
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'assets';self.assets(root,lock)
            with self.assertRaisesRegex(RuntimeError,'interrupted upload'):
                release.publish(api,'test/suite',lock,root,'notes')
        self.assertFalse(api.module_refs);self.assertFalse(api.module_objects)
        self.assertTrue(api.release['draft'])

    def test_permission_failure_during_tagging_keeps_draft(self):
        api,_,lock,_=self.prepared();post=api.post
        def denied(path,payload):
            if '/'.join(path.split('/')[1:3]) in api.module_repos:raise RuntimeError('HTTP 403: Contents write required')
            return post(path,payload)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'assets';self.assets(root,lock)
            with patch.object(api,'post',side_effect=denied),self.assertRaisesRegex(RuntimeError,'HTTP 403'):
                release.publish(api,'test/suite',lock,root,'notes')
        self.assertTrue(api.release['draft']);self.assertFalse(api.module_refs)

    def test_duplicate_repository_requires_one_unambiguous_commit(self):
        _,_,lock,_=self.prepared();entries=list(lock['components'].values())
        entries[1]['repository']=entries[0]['repository'].upper()
        self.assertEqual(len(release.component_tag_targets(lock,'test/suite')),len(entries)-1)
        entries[1]['commit']='f'*40
        with self.assertRaisesRegex(ValueError,'conflicting component tag targets'):
            release.component_tag_targets(lock,'test/suite')

    def test_changed_tag_during_tagging_blocks_publication(self):
        api,_,lock,_=self.prepared();post=api.post
        def changed(path,payload):
            result=post(path,payload)
            if len(api.module_refs)==len(lock['components']):
                api.module_refs[next(iter(api.module_refs))]={'object':{'sha':'f'*40,'type':'commit'}}
            return result
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)/'assets';self.assets(root,lock)
            with patch.object(api,'post',side_effect=changed),self.assertRaisesRegex(ValueError,'component tag'):
                release.publish(api,'test/suite',lock,root,'notes')
        self.assertTrue(api.release['draft'])

if __name__=='__main__':unittest.main()
