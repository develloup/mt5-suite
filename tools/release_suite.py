#!/usr/bin/env python3
"""Promote a recorded RC, build a stable baseline and publish checked release assets."""
import argparse
import base64
import copy
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import quote

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('marketforge',ROOT/'tools/marketforge.py')
mf=importlib.util.module_from_spec(spec);spec.loader.exec_module(mf)
OWN_PYTHON=set(mf.PYTHON_COMPONENTS.values())


class GitHub:
    def __init__(self,token=None):self.token=token
    def env(self):
        env=os.environ.copy()
        if self.token:env['GH_TOKEN']=self.token
        return env
    def request(self,path,data=None,method=None,missing=False,raw=False):
        command=['gh','api',path]
        if raw:command+=['-H','Accept: application/octet-stream']
        if data is not None:command+=['--input','-']
        if method:command+=['--method',method]
        result=subprocess.run(command,input=json.dumps(data).encode() if data is not None else None,
                              capture_output=True,env=self.env())
        if result.returncode:
            error=result.stderr.decode('utf-8',errors='replace')
            if missing and 'HTTP 404' in error:return None
            raise RuntimeError('GitHub request failed: '+path+'\n'+error)
        return result.stdout if raw else json.loads(result.stdout) if result.stdout else None
    def get(self,path,missing=False):return self.request(path,missing=missing)
    def post(self,path,data):return self.request(path,data,'POST')
    def patch(self,path,data):return self.request(path,data,'PATCH')
    def read_asset(self,repository,id):return self.request(f'repos/{repository}/releases/assets/{id}',raw=True)
    def delete_asset(self,repository,id):return self.request(f'repos/{repository}/releases/assets/{id}',method='DELETE')
    def upload(self,repository,tag,file):
        subprocess.run(['gh','release','upload',tag,str(file),'--repo',repository],check=True,env=self.env())


def contents(api,repository,path,ref,missing=False):
    result=api.get(f'repos/{repository}/contents/{quote(path,safe="/")}?ref={quote(ref,safe="")}',missing=missing)
    return None if result is None else json.loads(base64.b64decode(result['content']))


def expected_cells(lock):
    return [f'marketforge-python-{runner}-{minor}-{profile}'
            for runner in (lock['build']['linux_runner'],lock['build']['windows_runner'])
            for minor in lock['python']['supported_versions'] for profile in ('base','full')]


def stable_manifest(candidate,manifest_path,tooling_commit=None, *, historical_receipt=False):
    mf.validate(candidate,locked=True,historical_receipt=historical_receipt)
    version=mf.versions(candidate['version'])
    if not version['prerelease']:raise ValueError('Release Suite expects an RC version in the manifest')
    inventories=candidate.get('python_dependencies',{})
    if set(inventories)!=set(expected_cells(candidate)):raise ValueError('RC has no complete successful Python dependency baseline')
    for cell,packages in inventories.items():
        if not OWN_PYTHON.issubset(packages) or any(packages[name]!=version['python'] for name in OWN_PYTHON):
            raise ValueError('RC own Python distributions are missing or have another version: '+cell)
    if "inference_backends" in candidate and "native_backend_provenance" not in candidate:
        raise ValueError("RC has no complete native backend provenance")
    target='v'+version['numeric']
    value={k:copy.deepcopy(v) for k,v in candidate.items() if k not in {'suite_commit','promotion'}}
    value['version']=target
    for packages in value['python_dependencies'].values():
        for name in OWN_PYTHON:packages[name]=version['numeric']
    value['promotion']={'candidate':candidate['version'],'candidate_digest':mf.digest(candidate),
                        'source_suite_commit':candidate['suite_commit'],'manifest':manifest_path,
                        'branch':'marketforge-release/'+target}
    if tooling_commit is not None:
        if not mf.SHA.fullmatch(tooling_commit):raise ValueError('Tooling commit must be a full SHA')
        value['promotion']['tooling_commit']=tooling_commit
        value['promotion']['branch']+='-tooling-'+tooling_commit
    return mf.validate(value,historical_receipt=historical_receipt)


def peel_tag(api,repository,version):
    ref=api.get(f'repos/{repository}/git/ref/tags/{version}',missing=True)
    if ref is None:return None
    obj=ref['object']
    for _ in range(8):
        if obj['type']=='commit':return obj['sha']
        if obj['type']!='tag':raise ValueError('Release tag does not refer to a commit')
        obj=api.get(f'repos/{repository}/git/tags/{obj["sha"]}')['object']
    raise ValueError('Release tag chain is too deep')


def component_tag_targets(lock, repository):
    """Own source repositories only; never tag vcpkg, LightGBM or other dependencies."""
    if mf.versions(lock['version'])['prerelease']:
        raise ValueError('Component tagging is only allowed for a stable release')
    targets={}
    for key,entry in lock['components'].items():
        repo=entry['repository'];commit=entry.get('commit','')
        if not mf.REPO.fullmatch(repo) or not mf.SHA.fullmatch(commit):
            raise ValueError('Component tag requires repository/full locked SHA: '+key)
        if repo.casefold()==repository.casefold():
            raise ValueError('A component repository cannot also be the Suite repository')
        identity=repo.casefold()
        if identity in targets and targets[identity]['commit']!=commit:
            raise ValueError('One repository has conflicting component tag targets: '+repo)
        target=targets.setdefault(identity,{'repository':repo,'commit':commit,'components':[]})
        target['components'].append(key)
    return list(targets.values())


def check_component_tags(api, repository, lock, require_all=False):
    """Read-only preflight of ALL targets before any component tag is created."""
    targets=component_tag_targets(lock,repository)
    for target in targets:
        repo=target['repository'];commit=target['commit']
        source=api.get(f'repos/{repo}/git/commits/{commit}')
        if source.get('sha')!=commit:
            raise ValueError('Locked component commit is unavailable: '+repo+'@'+commit)
        existing=peel_tag(api,repo,lock['version'])
        if existing is not None and existing!=commit:
            raise ValueError('Existing component tag points to another commit; it will not be moved: '+repo+' '+lock['version'])
        if require_all and existing is None:
            raise ValueError('Published release is missing component tag: '+repo+' '+lock['version'])
        target['exists']=existing is not None
    return targets


def tag_components(api, repository, lock):
    # Cross-repository refs cannot be committed atomically. Keep successful tags
    # on failure; the Suite stays a draft and a retry creates only missing refs.
    targets=check_component_tags(api,repository,lock)
    for target in targets:
        repo=target['repository'];commit=target['commit']
        if not target['exists']:
            message=('MarketForge Suite '+lock['version']+'\nSuite: '+repository+'@'+lock['suite_commit']+
                     '\nComponents: '+', '.join(target['components'])+'\nSource: '+commit+
                     '\nLock SHA256: '+mf.digest(lock))
            annotated=api.post(f'repos/{repo}/git/tags',{'tag':lock['version'],'message':message,'object':commit,'type':'commit'})
            api.post(f'repos/{repo}/git/refs',{'ref':'refs/tags/'+lock['version'],'sha':annotated['sha']})
        print('Component tag '+lock['version']+': '+repo+' -> '+commit,flush=True)
    check_component_tags(api,repository,lock,require_all=True)


def release_assets(api,repository,id):
    result=[];page=1
    while True:
        rows=api.get(f'repos/{repository}/releases/{id}/assets?per_page=100&page={page}')
        result.extend(rows)
        if len(rows)<100:return result
        page+=1


def verify_published(api,repository,release,lock):
    if release.get('prerelease'):raise ValueError('Published stable tag is marked as a prerelease; it will not be changed automatically')
    assets=release_assets(api,repository,release['id']);by_name={x['name']:x for x in assets}
    if 'release-assets.json' not in by_name:raise ValueError('Published release lacks its asset manifest; it will not be overwritten')
    plan=json.loads(api.read_asset(repository,by_name['release-assets.json']['id']))
    if plan.get('version')!=lock['version'] or plan.get('lock_digest')!=mf.digest(lock):raise ValueError('Published release belongs to another baseline')
    if set(by_name)!=set(plan['assets'])|{'release-assets.json'}:raise ValueError('Published release asset set differs from its manifest')
    for name,expected in plan['assets'].items():
        if by_name[name].get('state')!='uploaded' or by_name[name].get('digest')!='sha256:'+expected['sha256'] or by_name[name].get('size')!=expected['size']:
            raise ValueError('Published release asset digest/size mismatch: '+name)
    check_component_tags(api,repository,lock,require_all=True)
    return release['html_url']


def first_difference(expected,actual,path='suite.json'):
    """Compare the entire JSON document, including unknown/future fields and types."""
    if type(expected) is not type(actual):return path
    if isinstance(expected,dict):
        for key in sorted(set(expected)|set(actual)):
            if key not in expected or key not in actual:return path+'.'+key
            difference=first_difference(expected[key],actual[key],path+'.'+key)
            if difference:return difference
    elif isinstance(expected,list):
        if len(expected)!=len(actual):return path
        for index,(left,right) in enumerate(zip(expected,actual)):
            difference=first_difference(left,right,path+'['+str(index)+']')
            if difference:return difference
    elif expected!=actual:return path
    return None


def verify_rc_configuration(current,original,candidate):
    mf.validate(candidate,locked=True)
    mf.validate(original)
    difference=first_difference(original,current)
    if difference:raise ValueError('Manifest differs from the successful RC: '+difference)
    # Reconstruct the recorded lock without resolving ANY mutable source ref.
    # Only the generated Suite tooling SHA and measured dependency inventory
    # differ from the original user manifest; no manifest field is ignored above.
    expected=copy.deepcopy(original);expected['suite_commit']=candidate['suite_commit']
    if set(expected['components'])!=set(candidate['components']):
        raise ValueError('RC lock has another component set')
    for key,entry in expected['components'].items():
        commit=candidate['components'][key]['commit']
        if 'commit' in entry and entry['commit']!=commit:
            raise ValueError('RC lock changed an explicitly pinned module SHA: '+key)
        entry['commit']=commit;entry.pop('ref',None)
        if original['python'].get('profile_source') == 'component' and key in mf.PYTHON_COMPONENTS:
            if 'python_metadata' in candidate['components'][key]:
                entry['python_metadata'] = copy.deepcopy(candidate['components'][key]['python_metadata'])
    # DSL sources are immutable release inputs as well, not version-tagged
    # runtime components. Validate their pins against the original manifest.
    for key, entry in expected.get('dsl_sources', {}).items():
        commit = candidate['dsl_sources'][key]['commit']
        if 'commit' in entry and entry['commit'] != commit:
            raise ValueError('RC lock changed an explicitly pinned DSL source SHA: '+key)
        entry['commit'] = commit
        entry.pop('ref', None)
    mf.project_component_runtime(expected, required=True)
    if original['build'].get('workspace_source') == 'component' and 'workspace_layout' in candidate:
        expected['workspace_layout'] = copy.deepcopy(candidate['workspace_layout'])
    difference=first_difference({k:v for k,v in expected.items() if k not in {'python_dependencies','native_backend_provenance','dukascopy_lock'}},
                                {k:v for k,v in candidate.items() if k not in {'python_dependencies','native_backend_provenance','dukascopy_lock'}},'RC lock')
    if difference:raise ValueError('RC lock differs from its original manifest: '+difference)
    if 'dukascopy_lock' in original and original['dukascopy_lock']!=candidate.get('dukascopy_lock'):
        raise ValueError('RC lock differs from explicitly pinned npm baseline')


def promotion_info(lock,url=None):
    promotion=lock['promotion']
    return {'version':lock['version'],'source_commit':lock['suite_commit'],'branch':promotion['branch'],
            'tooling_commit':promotion.get('tooling_commit',promotion['source_suite_commit']),
            'already_published':bool(url),'url':url,'candidate':promotion['candidate'],
            'candidate_digest':promotion['candidate_digest']}


def prepare(api,repository,current,head,manifest_path):
    mf.validate(current)
    if not mf.SHA.fullmatch(head):raise ValueError('Tooling commit must be a full SHA')
    if not mf.REPO.fullmatch(repository):raise ValueError('Invalid Suite repository')
    relative=Path(manifest_path)
    if relative.is_absolute() or '..' in relative.parts or not re.fullmatch(r'[A-Za-z0-9_./-]+',manifest_path):raise ValueError('Manifest must be a repository-relative JSON path')
    if not mf.versions(current['version'])['prerelease']:raise ValueError('Select the RC manifest; stable versions are derived automatically')
    candidate=contents(api,repository,'candidates/'+current['version']+'.json','marketforge-candidates',missing=True)
    if candidate is None:raise ValueError('No successful recorded RC baseline. Run Build Suite for this RC first.')
    mf.validate(candidate,locked=True)
    if candidate.get("dsl_sources"):
        raise ValueError("Private DSL candidate cannot be promoted; build a new public RC")
    original=contents(api,repository,manifest_path,candidate['suite_commit'])
    verify_rc_configuration(current,original,candidate)
    promoted=stable_manifest(candidate,manifest_path,head)
    version=promoted['version'];branch=promoted['promotion']['branch']
    check_component_tags(api,repository,promoted)
    receipt_path='releases/'+version+'.json'
    receipt={'version':version,'candidate':candidate,'tooling_commit':head}
    tag=peel_tag(api,repository,version)
    existing=api.get(f'repos/{repository}/releases/tags/{version}',missing=True)
    if existing and not existing['draft']:
        # A newer caller/tooling commit must not create another branch/tag for an
        # already published version. Verify its original immutable provenance.
        if tag is None:raise ValueError('Published release lacks its stable tag')
        stored=contents(api,repository,manifest_path,tag)
        evidence=contents(api,repository,receipt_path,tag)
        recorded_tooling=stored.get('promotion',{}).get('tooling_commit')
        expected=stable_manifest(candidate,manifest_path,recorded_tooling)
        expected_receipt={'version':version,'candidate':candidate}
        if recorded_tooling is not None:expected_receipt['tooling_commit']=recorded_tooling
        if first_difference(expected,stored) or first_difference(expected_receipt,evidence):
            raise ValueError('Published release belongs to another RC baseline')
        lock=mf.freeze(stored,tag,lambda *_:(_ for _ in ()).throw(ValueError('Published release must pin all module SHAs')))
        return lock,promotion_info(lock,verify_published(api,repository,existing,lock))
    mf.dukascopy_record(candidate,required=True)
    ref=api.get(f'repos/{repository}/git/ref/heads/{branch}',missing=True)
    # Never move an existing stable tag, including a tag attached to a draft.
    if tag is not None and (ref is None or ref['object']['sha']!=tag):
        raise ValueError('Stable tag already points to another commit; it will not be moved')
    if ref is None:
        parent=api.get(f'repos/{repository}/git/commits/{head}')
        tree=api.post(f'repos/{repository}/git/trees',{'base_tree':parent['tree']['sha'],'tree':[
            {'path':manifest_path,'mode':'100644','type':'blob','content':json.dumps(promoted,indent=2,sort_keys=True)+'\n'},
            {'path':receipt_path,'mode':'100644','type':'blob','content':json.dumps(receipt,indent=2,sort_keys=True)+'\n'}]})
        commit=api.post(f'repos/{repository}/git/commits',{'message':'Release MarketForge '+version+' from '+candidate['version'],
                                                       'tree':tree['sha'],'parents':[head]})
        api.post(f'repos/{repository}/git/refs',{'ref':'refs/heads/'+branch,'sha':commit['sha']})
        sha=commit['sha']
    else:sha=ref['object']['sha']
    if first_difference(contents(api,repository,manifest_path,sha),promoted) or first_difference(contents(api,repository,receipt_path,sha),receipt):
        raise ValueError('Release branch already contains another promotion; it will not be overwritten')
    comparison=api.get(f'repos/{repository}/compare/{head}...{sha}')
    if comparison['total_commits']!=1 or {x['filename'] for x in comparison['files']}!={manifest_path,receipt_path}:
        raise ValueError('Release recipe differs beyond the manifest and promotion receipt')
    lock=mf.freeze(promoted,sha,lambda *_:(_ for _ in ()).throw(ValueError('Promotion must contain only full SHAs')))
    return lock,promotion_info(lock)


def verify_build(candidate,lock,bundle):
    mf.validate(lock,locked=True)
    expected=stable_manifest(candidate,lock['promotion']['manifest'],lock['promotion'].get('tooling_commit'))
    if {k:v for k,v in lock.items() if k!='suite_commit'}!=expected:raise ValueError('Stable build deviated from the promoted RC')
    summary=mf.read(bundle/'summary.json')
    if not summary.get('success') or summary.get('lock_digest')!=mf.digest(lock):raise ValueError('Stable Suite build is incomplete or mixed')
    hashes=mf.read(bundle/'SHA256SUMS.json')
    # Nested producer checksums belong to the outer manifest too.
    actual={p.relative_to(bundle).as_posix() for p in bundle.rglob('*') if p.is_file() and p!=bundle/'SHA256SUMS.json'}
    if actual!=set(hashes):raise ValueError('Suite artifact file set changed after assembly')
    for name,expected_hash in hashes.items():
        path=bundle/name
        if Path(name).is_absolute() or '..' in Path(name).parts or mf.file_sha256(path)!=expected_hash:
            raise ValueError('Suite artifact checksum mismatch: '+name)
    actual_pins=mf.read(bundle/'python-dependencies.json')
    if actual_pins!=lock['python_dependencies']:raise ValueError('Stable runtime dependency versions differ from the selected RC baseline')
    # Re-run the original collector's complete build/package/installation success/version contract.
    import tempfile
    with tempfile.TemporaryDirectory() as d:mf.collect(lock,bundle,Path(d)/'rechecked')


def stage_assets(lock,bundle,output):
    if output.exists():raise ValueError('Use a NEW release staging directory')
    output.mkdir(parents=True)
    version=lock['version'];systems=(lock['build']['linux_runner'],lock['build']['windows_runner'])
    wanted=[]
    for runner,platform in zip(systems,('linux','windows')):
        native=bundle/('marketforge-cpp-'+runner)
        for kind, family in mf.native_archive_specs(lock, platform):
            name=f'marketforge-{version}-{kind}-{platform}-x64-{family}.zip'
            matches=list(native.rglob(name))
            if len(matches)!=1:raise ValueError('Missing/ambiguous native release archive: '+name)
            wanted.append(matches[0])
        installer=bundle/('marketforge-installers-'+runner)
        name=(f'marketforge-{version}-windows-x64-setup.exe' if platform=='windows' else f'marketforge-suite_{version[1:]}_amd64.deb')
        matches=list(installer.rglob(name))
        if len(matches)!=1:raise ValueError('Missing/ambiguous installer: '+name)
        wanted.append(matches[0])
    if lock.get('dsl_sources'):
        dsl = bundle / 'marketforge-dsl'
        dsl_summary = mf.read(dsl / 'summary.json')
        dsl_identity = mf.read(dsl / 'marketforge-versions.json')
        if (not dsl_summary.get('success') or dsl_identity.get('version') != version or
                dsl_identity.get('lock_digest') != mf.digest(lock)):
            raise ValueError('Missing/invalid DSL release gate')
        dsl_archive = dsl / f'marketforge-{version}-dsl-configurations.zip'
        if not dsl_archive.is_file() or mf.file_sha256(dsl_archive) != dsl_summary.get('sha256'):
            raise ValueError('DSL release archive checksum mismatch')
        mf.verify_dsl_archive(dsl_archive)
        mf.verify_dsl_attestation(lock, dsl)
        wanted.append(dsl_archive)
        # Make the independently verifiable provenance available to consumers of
        # the public release, not only to the temporary CI assembly workspace.
        for suffix, source in (('dsl-build-attestation.json', dsl / 'dsl-build-attestation.json'),
                               ('dsl-python-runtime.json', dsl / 'dsl-python-runtime.json')):
            target = output / f'marketforge-{version}-{suffix}'
            if target.exists():
                raise ValueError('Duplicate DSL attestation release asset')
            shutil.copy2(source, target)

    for source in wanted:
        if version not in source.name and version[1:].replace('-rc','~rc') not in source.name:raise ValueError('Unversioned release asset: '+source.name)
        if (output/source.name).exists():raise ValueError('Duplicate release asset name')
        shutil.copy2(source,output/source.name)
    mf.write(output/'installation-verification.json',{runner:mf.read(bundle/('marketforge-validation-'+runner)/'installation.json') for runner in systems})
    for name in ('suite.lock.json','python-dependencies.json',
                 *(('native-backend-provenance.json',) if 'inference_backends' in lock else ())):
        shutil.copy2(bundle/name,output/name)
    return output


def publish(api,repository,lock,output,body, *, build_store=None, build_snapshot=None):
    if lock.get("dsl_sources"):
        raise ValueError("Private DSL releases cannot be published")
    mf.validate(lock,locked=True)
    if mf.versions(lock['version'])['prerelease'] or not lock.get('promotion'):raise ValueError('Only a promoted stable baseline can be published')
    plan=mf.read(output/'release-assets.json')
    if plan.get('version')!=lock['version'] or plan.get('lock_digest')!=mf.digest(lock):raise ValueError('Asset plan belongs to another release')
    actual={p.name for p in output.iterdir() if p.is_file()}
    if actual!=set(plan['assets'])|{'release-assets.json'}:raise ValueError('Unexpected release files')
    for name,info in plan['assets'].items():
        file=output/name
        if mf.file_sha256(file)!=info['sha256'] or file.stat().st_size!=info['size']:raise ValueError('Release asset changed: '+name)
    version=lock['version'];tag=peel_tag(api,repository,version)
    if tag is not None and tag!=lock['suite_commit']:raise ValueError('Existing tag points to another commit')
    previous=api.get(f'repos/{repository}/releases/tags/{version}',missing=True)
    if previous and not previous['draft']:return verify_published(api,repository,previous,lock)
    if build_store is not None:
        build_store.check_release(write=True)
        if previous and previous['id'] != build_store.release_id:raise ValueError('Different stable draft')
        previous = build_store.check_release(write=True)
        from finalize_rc import snapshot
        if snapshot(build_store, build_snapshot) != build_snapshot:raise ValueError('Build assets changed')
    if previous and build_store is None and tag!=lock['suite_commit']:raise ValueError('Existing draft lacks the matching stable tag')
    check_component_tags(api,repository,lock)
    if tag is None:
        annotated=api.post(f'repos/{repository}/git/tags',{'tag':version,'message':'MarketForge Suite '+version,
                                                         'object':lock['suite_commit'],'type':'commit'})
        api.post(f'repos/{repository}/git/refs',{'ref':'refs/tags/'+version,'sha':annotated['sha']})
    if previous is None:
        previous=api.post(f'repos/{repository}/releases',{'tag_name':version,'target_commitish':lock['suite_commit'],
                    'name':'MarketForge Suite '+version,'body':body,'draft':True,'prerelease':False})
    elif build_store is None:api.patch(f'repos/{repository}/releases/{previous["id"]}',{'body':body,'name':'MarketForge Suite '+version})
    remote=release_assets(api,repository,previous['id']);remote_by_name={x['name']:x for x in remote}
    if set(remote_by_name)-actual-set(build_snapshot or {}):raise ValueError('Existing draft has unexpected assets; review it before retrying')
    # A retry never destroys a different uploaded file. Missing files may be added.
    files={p.name:p for p in output.iterdir() if p.is_file()}
    for name,file in sorted(files.items()):
        expected='sha256:'+mf.file_sha256(file)
        if name in remote_by_name:
            if remote_by_name[name].get('digest')!=expected or remote_by_name[name].get('size')!=file.stat().st_size:
                raise ValueError('Draft asset differs from this build; it will not be overwritten: '+name)
        else:api.upload(repository,version,file)
    uploaded=release_assets(api,repository,previous['id'])
    if build_store is not None:
        rows = {x['name']: x for x in uploaded}
        if set(rows) != actual | set(build_snapshot):raise ValueError('Unexpected staged assets')
        for name, file in files.items():
            row = rows[name]
            if row.get('state') != 'uploaded' or row.get('digest') != 'sha256:'+mf.file_sha256(file) or row.get('size') != file.stat().st_size:
                raise ValueError('Staged asset failed verification: '+name)
        build_store.check_release(write=True)
        for name, identity in build_snapshot.items():
            row = rows[name]
            if (row['id'], row['size'], row['digest']) != identity:raise ValueError('Build asset changed: '+name)
        for identity in build_snapshot.values():api.delete_asset(repository,identity[0])
        uploaded=release_assets(api,repository,previous['id'])
    if {x['name'] for x in uploaded}!=actual:raise ValueError('Release upload is incomplete; draft retained')
    for asset in uploaded:
        file=files[asset['name']]
        if asset.get('state')!='uploaded' or asset.get('digest')!='sha256:'+mf.file_sha256(file) or asset.get('size')!=file.stat().st_size:
            raise ValueError('Uploaded asset failed digest/size verification; draft retained')
    if peel_tag(api,repository,version)!=lock['suite_commit']:raise ValueError('Tag target changed during upload; draft retained')
    tag_components(api,repository,lock)
    if peel_tag(api,repository,version)!=lock['suite_commit']:raise ValueError('Suite tag changed during component tagging; draft retained')
    result=api.patch(f'repos/{repository}/releases/{previous["id"]}',{'draft':False,'prerelease':False,'make_latest':'legacy', **({'body':body,'name':'MarketForge Suite '+version} if build_store is not None else {})})
    return result['html_url']


def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=('prepare','stage','publish'))
    parser.add_argument('--manifest',type=Path,default=Path('suite.json'));parser.add_argument('--lock',type=Path,default=ROOT/'.marketforge/lock.json')
    parser.add_argument('--bundle',type=Path,default=ROOT/'release-input');parser.add_argument('--output',type=Path,default=ROOT/'release-assets')
    args=parser.parse_args();repository=os.environ['GITHUB_REPOSITORY'];api=GitHub()
    if args.command=='prepare':
        if not os.environ.get('GH_TOKEN'):raise ValueError('Set SUITE_RELEASE_TOKEN with Contents write access to the Suite and all component repositories before starting Release Suite')
        head=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip()
        lock,info=prepare(api,repository,mf.read(ROOT/args.manifest),head,args.manifest.as_posix())
        mf.write(args.lock,lock);mf.write(args.lock.parent/'promotion.json',info)
        if os.environ.get('GITHUB_OUTPUT'):
            with Path(os.environ['GITHUB_OUTPUT']).open('a',encoding='utf-8') as stream:
                for key,value in {**info,'retention':lock['build']['artifact_retention_days'],'tool_python':lock['build']['tool_python']}.items():
                    if key in {'version','source_commit','already_published','url','retention','tool_python'}:
                        stream.write(key+'='+(str(value).lower() if isinstance(value,bool) else str(value or ''))+'\n')
    else:
        lock=mf.read(args.lock)
        if args.command=='stage':
            candidate=contents(api,repository,'candidates/'+lock['promotion']['candidate']+'.json','marketforge-candidates')
            verify_build(candidate,lock,args.bundle)
            stage_assets(lock,args.bundle,args.output)
            spec=importlib.util.spec_from_file_location('release_notes',ROOT/'tools/release_notes.py');notes=importlib.util.module_from_spec(spec);spec.loader.exec_module(notes)
            notes.generate(api,GitHub(os.environ.get('MF_SOURCE_TOKEN')),repository,lock,candidate,args.bundle,args.output)
        else:print(publish(api,repository,lock,args.output,(args.output/'RELEASE_NOTES.md').read_text(encoding='utf-8')))


if __name__=='__main__':main()
