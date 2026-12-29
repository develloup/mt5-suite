import base64
import io
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import unquote

ROOT=Path(__file__).resolve().parents[1]
def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'tools'/(name+'.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);return m
release=load('release_suite');notes=load('release_notes');mf=release.mf


def baseline():
    manifest=mf.read(ROOT/'suite.json');manifest['version']='v1.0.0-rc6';manifest['verification']={'upgrade_from':None}
    manifest.pop('promotion',None);manifest.pop('python_dependencies',None);manifest.pop('inference_backends',None);manifest.pop('runtime_layout',None);manifest["build"].pop("dukascopy_qualification_source", None);manifest["build"].pop("external_runtime_source", None)
    # The historical RC fixture predates component-owned workspace and S6
    # test evidence. Do not inherit new release policies from today's manifest.
    manifest['build'].pop('workspace_source', None)
    manifest['build'].pop(mf.component_tests.POLICY_KEY, None)
    for entry in manifest['components'].values():entry.pop('commit',None);entry['ref']='main'
    lock=mf.freeze(manifest,'a'*40,lambda *_:'b'*40)
    lock['python_dependencies']={cell:{**{name:'1.0.0rc6' for name in release.OWN_PYTHON},'numpy':'2.0.0'} for cell in release.expected_cells(lock)}
    return manifest,lock


class FakeGitHub:
    """In-memory GitHub protocol. No gh, network, repository write or workflow run."""
    def __init__(self,manifest,candidate):
        self.manifest=manifest;self.candidate=candidate;self.files={};self.branch=None;self.tag=None;self.tag_target='c'*40
        self.release=None;self.assets=[];self.bytes={};self.writes=[];self.uploads=[];self.fail_after=None
        self.module_repos={entry['repository'] for entry in candidate['components'].values()} if candidate else set()
        self.module_refs={};self.module_objects={};self.fail_module_after=None
        self.rc_manifest=copy.deepcopy(manifest);self.branches={};self.snapshots={}
    def get(self,path,missing=False):
        repo='/'.join(path.split('/')[1:3])
        if repo in self.module_repos:
            if '/git/commits/' in path:return {'sha':path.rsplit('/',1)[1]}
            if '/git/ref/tags/' in path:return self.module_refs.get((repo,path.rsplit('/',1)[1]))
            if '/git/tags/' in path:return {'object':{'sha':self.module_objects[(repo,path.rsplit('/',1)[1])],'type':'commit'}}
            raise AssertionError(path)
        if '/contents/candidates/' in path:return self.encode(self.candidate) if self.candidate else None
        if '/contents/' in path:
            key=path.split('/contents/',1)[1].split('?')[0]
            ref=unquote(path.split('?ref=',1)[1])
            if self.candidate and ref==self.candidate['suite_commit']:return self.encode(self.rc_manifest)
            files=self.snapshots.get(ref,self.files)
            if key not in files:raise AssertionError(path)
            return self.encode(json.loads(files[key]))
        if '/git/ref/heads/' in path:
            sha=self.branches.get(path.split('/git/ref/heads/',1)[1])
            return {'object':{'sha':sha,'type':'commit'}} if sha else None
        if '/git/ref/tags/' in path:return {'object':{'sha':'d'*40,'type':'tag'}} if self.tag else None
        if '/git/tags/' in path:return {'object':{'sha':self.tag_target,'type':'commit'}}
        if '/git/commits/' in path:return {'tree':{'sha':'1'*40}}
        if '/compare/' in path:return {'total_commits':1,'files':[{'filename':n} for n in self.files]}
        if '/releases/tags/' in path:return copy.deepcopy(self.release)
        if '/releases/latest' in path:return None
        if '/assets?' in path:return copy.deepcopy(self.assets)
        raise AssertionError(path)
    @staticmethod
    def encode(value):return {'content':base64.b64encode(json.dumps(value).encode()).decode()}
    def post(self,path,data):
        repo='/'.join(path.split('/')[1:3])
        if repo in self.module_repos and path.endswith('/git/refs') and self.fail_module_after is not None and len(self.module_refs)>=self.fail_module_after:
            self.fail_module_after=None;raise RuntimeError('simulated interrupted component tagging')
        self.writes.append(('POST',path,copy.deepcopy(data)))
        if repo in self.module_repos:
            if path.endswith('/git/tags'):
                sha=format(len(self.module_objects)+1,'040x');self.module_objects[(repo,sha)]=data['object'];return {'sha':sha}
            if path.endswith('/git/refs'):
                self.module_refs[(repo,data['ref'].removeprefix('refs/tags/'))]={'object':{'sha':data['sha'],'type':'tag'}};return {'ref':data['ref']}
            raise AssertionError(path)
        if path.endswith('/git/trees'):
            self.files={x['path']:x['content'] for x in data['tree']};return {'sha':'2'*40}
        if path.endswith('/git/commits'):
            sha='c'*40 if not self.snapshots else format(len(self.snapshots)+128,'040x')
            self.snapshots[sha]=self.files;return {'sha':sha}
        if path.endswith('/git/refs'):
            if data['ref'].startswith('refs/heads/'):
                self.branch=data['sha'];self.branches[data['ref'].removeprefix('refs/heads/')]=data['sha']
            else:self.tag=data['sha']
            return {'ref':data['ref']}
        if path.endswith('/git/tags'):self.tag_target=data['object'];return {'sha':'d'*40}
        if path.endswith('/releases'):
            self.release={**copy.deepcopy(data),'id':8,'html_url':'https://github.com/test/suite/releases/tag/'+data['tag_name']};return copy.deepcopy(self.release)
        raise AssertionError(path)
    def patch(self,path,data):
        self.writes.append(('PATCH',path,copy.deepcopy(data)));self.release.update(data);return copy.deepcopy(self.release)
    def upload(self,repository,tag,file):
        if self.fail_after is not None and len(self.uploads)>=self.fail_after:
            self.fail_after=None;raise RuntimeError('simulated interrupted upload')
        self.uploads.append(file.name);value=file.read_bytes();id=len(self.assets)+1
        self.assets.append({'name':file.name,'id':id,'digest':'sha256:'+hashlib.sha256(value).hexdigest(),'size':len(value),'state':'uploaded'})
        self.bytes[id]=value
    def read_asset(self,repository,id):return self.bytes[id]


class ReleaseTests(unittest.TestCase):
    def prepared(self):
        manifest,candidate=baseline();api=FakeGitHub(manifest,candidate)
        lock,info=release.prepare(api,'test/suite',manifest,'a'*40,'suite.json')
        return api,candidate,lock,info

    def assets(self,root,lock):
        root.mkdir();(root/'payload.zip').write_bytes(b'checked payload');mf.write(root/'suite.lock.json',lock)
        (root/'RELEASE_NOTES.md').write_text('release notes')
        notes.asset_manifest(lock,root)

    def test_rc6_promotes_same_sources_and_pins_into_stable_commit_without_tag(self):
        api,candidate,lock,info=self.prepared()
        self.assertEqual(lock['version'],'v1.0.0');self.assertEqual(info['source_commit'],'c'*40)
        self.assertEqual(lock['components'],candidate['components']);self.assertEqual(lock['dependencies'],candidate['dependencies'])
        self.assertTrue(all(pins['numpy']=='2.0.0' and pins['mt5-trading-common']=='1.0.0' for pins in lock['python_dependencies'].values()))
        self.assertEqual(set(api.files),{'suite.json','releases/v1.0.0.json'})
        self.assertEqual(lock['promotion']['candidate_digest'],mf.digest(candidate))
        self.assertFalse(api.tag);self.assertIsNone(api.release)

    def test_repeated_prepare_reuses_exact_commit_without_writes(self):
        api,candidate,lock,info=self.prepared();count=len(api.writes)
        repeated,again=release.prepare(api,'test/suite',api.manifest,'a'*40,'suite.json')
        self.assertEqual(repeated,lock);self.assertEqual(again,info);self.assertEqual(len(api.writes),count)

    def test_missing_candidate_changed_manifest_or_incomplete_inventory_fail_early(self):
        manifest,candidate=baseline()
        for altered,head in [(None,'a'*40),({**candidate,'python_dependencies':{}},'a'*40)]:
            api=FakeGitHub(manifest,altered)
            with self.assertRaises(ValueError):release.prepare(api,'test/suite',manifest,head,'suite.json')
            self.assertFalse(api.writes)

    def test_existing_different_release_branch_or_tag_is_never_overwritten(self):
        api,candidate,lock,info=self.prepared();count=len(api.writes)
        api.files['suite.json']=json.dumps({'different':True})
        with self.assertRaisesRegex(ValueError,'another promotion'):release.prepare(api,'test/suite',api.manifest,'a'*40,'suite.json')
        self.assertEqual(len(api.writes),count)
        api,candidate,lock,info=self.prepared();api.tag=True;api.tag_target='f'*40
        with self.assertRaisesRegex(ValueError,'another commit'):release.prepare(api,'test/suite',api.manifest,'a'*40,'suite.json')

    def test_interrupted_upload_retains_draft_and_retry_only_adds_missing_assets(self):
        api,candidate,lock,info=self.prepared()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'assets';self.assets(root,lock);api.fail_after=2
            with self.assertRaisesRegex(RuntimeError,'interrupted'):release.publish(api,'test/suite',lock,root,'notes')
            self.assertTrue(api.release['draft']);self.assertEqual(len(api.uploads),2)
            first=set(api.uploads)
            url=release.publish(api,'test/suite',lock,root,'notes')
            self.assertFalse(api.release['draft']);self.assertTrue(url.endswith('/v1.0.0'))
            self.assertEqual(len(api.uploads),len(set(api.uploads)));self.assertTrue(first.issubset(api.uploads))
            before=len(api.writes)
            self.assertEqual(release.publish(api,'test/suite',lock,root,'notes'),url)
            self.assertEqual(len(api.writes),before)
            _,again=release.prepare(api,'test/suite',api.manifest,'a'*40,'suite.json')
            self.assertTrue(again['already_published'])

    def test_changed_local_asset_or_remote_digest_blocks_publication(self):
        api,candidate,lock,info=self.prepared()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'assets';self.assets(root,lock);(root/'payload.zip').write_bytes(b'changed')
            before=len(api.writes)
            with self.assertRaisesRegex(ValueError,'asset changed'):release.publish(api,'test/suite',lock,root,'notes')
            self.assertEqual(len(api.writes),before);self.assertIsNone(api.release)
        api,candidate,lock,info=self.prepared()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)/'assets';self.assets(root,lock);api.fail_after=1
            with self.assertRaises(RuntimeError):release.publish(api,'test/suite',lock,root,'notes')
            api.assets[0]['digest']='sha256:bad'
            with self.assertRaisesRegex(ValueError,'will not be overwritten'):release.publish(api,'test/suite',lock,root,'notes')
            self.assertTrue(api.release['draft'])

    def test_stable_version_cannot_be_recorded_as_candidate(self):
        manifest,candidate=baseline();candidate['version']='v1.0.0'
        with self.assertRaisesRegex(ValueError,'RC version'):release.stable_manifest(candidate,'suite.json')
        with self.assertRaisesRegex(ValueError,'Only RC'):mf.record_candidate(candidate,'test/suite',{})


class ReleaseNotesTests(unittest.TestCase):
    def commit(self,i,coauthor=False):
        return {'sha':f'{i:040x}','author':{'login':'author'+str(i)},'commit':{'message':'change '+str(i)+('\n\nCo-authored-by: Other <42+other@users.noreply.github.com>' if coauthor else ''),'author':{'name':'Person','email':'private@example.invalid','date':'2026-01-01T00:00:00Z'}}}

    def test_compare_history_includes_every_page_not_just_first_100(self):
        rows=[self.commit(i) for i in range(101)];calls=[]
        class API:
            def get(inner,path):
                calls.append(path);page=int(path.rsplit('=',1)[1]);return {'commits':rows[(page-1)*100:page*100],'total_commits':101,'status':'ahead'}
        result=notes.commits(API(),'owner/repo','b'*40,'a'*40)
        self.assertEqual(len(result['commits']),101);self.assertEqual(len(calls),2)

    def test_all_repositories_and_coauthors_are_in_changelog_without_email_fields(self):
        manifest,candidate=baseline();promoted=release.stable_manifest(candidate,'suite.json');lock=mf.freeze(promoted,'c'*40,lambda *_:'d'*40)
        commit=self.commit(1,True)
        class API:
            def get(inner,path):return [commit]
        markdown,metadata=notes.changelog(API(),API(),'test/suite',lock,candidate)
        self.assertEqual(len(metadata['repositories']),1+len(lock['components']));self.assertIn('@other',metadata['contributors'])
        self.assertNotIn('private@example.invalid',json.dumps(metadata));self.assertNotIn('users.noreply.github.com',json.dumps(metadata))
        self.assertEqual(markdown.count('[`000000000000`]'),1+len(lock['components']))

    def test_changelog_accepts_historical_stable_lock_without_dsl(self):
        _,candidate=baseline()
        old=mf.freeze(release.stable_manifest(candidate,'suite.json'),
                      'c'*40,lambda *_:'d'*40)
        current=copy.deepcopy(old)
        current['version']='v1.1.0';current['suite_commit']='e'*40
        old.pop('dsl_sources')
        previous={'tag_name':'v1.0.0','assets':[{'name':'suite.lock.json','id':42}]}
        calls=[]
        class API:
            def read_asset(inner,repository,id):
                self.assertEqual(id,42);return json.dumps(old).encode()
            def get(inner,path):
                calls.append(path);return {'commits':[],'total_commits':0,'status':'ahead'}
        _,metadata=notes.changelog(API(),API(),'test/suite',current,candidate,previous)
        self.assertEqual(metadata['previous'],'v1.0.0')
        self.assertEqual(metadata['repositories'][0]['base'],'c'*40)
        self.assertIn('c'*40+'...'+'e'*40,calls[0])
        old['version']='v1.1.0';previous['tag_name']='v1.1.0'
        with self.assertRaisesRegex(ValueError,'DSL source repositories'):
            notes.changelog(API(),API(),'test/suite',current,candidate,previous)

    def test_wheel_line_endings_only_normalize_utf8_text(self):
        for name in ('LICENSE','NOTICE','defaults.jsonnet','launch.ps1','README','resources/icon.svg'):
            with self.subTest(name=name):
                self.assertEqual(notes.normalize_wheel_text(name,'Grüße\r\nText\r\n'.encode()),
                                 'Grüße\nText\n'.encode())
        for name,data in (('blob.bin',b'ASCII\r\n'),('data.unknown',b'\x00\r\n'),
                          ('bad.txt',b'\xff\r\n'),('data.unknown',b'\x01\r\n')):
            with self.subTest(name=name):
                self.assertEqual(notes.normalize_wheel_text(name,data),data)
        self.assertNotEqual(notes.normalize_wheel_text('LICENSE',b'License A\r\n'),
                            notes.normalize_wheel_text('LICENSE',b'License B\n'))
        self.assertEqual(notes.normalize_wheel_text('script.py',b'A\rB\r\n'),b'A\rB\n')

    def test_wheel_differences_reports_members_and_binary_changes(self):
        expected={'LICENSE':b'License A\n','blob.bin':b'X\n','missing':b'M'}
        actual={'LICENSE':b'License B\n','blob.bin':b'X\r\n','extra':b'E'}
        differences='\n'.join(notes.wheel_differences(expected,actual))
        for value in ('LICENSE','blob.bin','missing missing','unexpected extra','sha256='):
            self.assertIn(value,differences)
        self.assertEqual(notes.wheel_differences(expected,expected),[])
        self.assertIn('more differing members',notes.wheel_differences(expected,actual,limit=1)[-1])

    def test_cpu_index_resolves_only_exact_official_wheel_and_preserves_hash(self):
        wheel='torch-2.0+cpu-cp312-cp312-linux_x86_64.whl'
        html=('<a href="https://download.pytorch.org/whl/cpu/'+wheel.replace('+','%2B')+'#sha256='+('a'*64)+'">torch</a>').encode()
        with patch.object(notes.urllib.request,'urlopen',return_value=io.BytesIO(html)):
            result=notes.cpu_links({wheel})
        self.assertTrue(result[wheel].endswith('#sha256'+'='+('a'*64)))
        with patch.object(notes.urllib.request,'urlopen',return_value=io.BytesIO(b'<html></html>')):
            with self.assertRaisesRegex(ValueError,'no longer available'):notes.cpu_links({wheel})

    def test_incomplete_paginated_comparison_does_not_silently_drop_commits(self):
        class API:
            def get(inner,path):return {'commits':[],'total_commits':1,'status':'ahead'}
        with self.assertRaisesRegex(ValueError,'Incomplete'):notes.commits(API(),'owner/repo','b'*40,'a'*40)


if __name__=='__main__':unittest.main()
