"""Complete multi-repository commit history and installable Python release assets."""
import configparser
import email.parser
from html.parser import HTMLParser
import importlib.util
import json
from pathlib import Path
import re
import shutil
import urllib.request
import unicodedata
from urllib.parse import quote,unquote,urljoin,urlsplit
import zipfile

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('mf',ROOT/'tools/marketforge.py');mf=importlib.util.module_from_spec(spec);spec.loader.exec_module(mf)


def commits(api,repository,head,base=None):
    rows=[];page=1;seen=set();total=None;status='initial'
    if base==head:return {'base':base,'head':head,'status':'identical','commits':[]}
    while True:
        endpoint=(f'repos/{repository}/compare/{base}...{head}' if base else f'repos/{repository}/commits')
        endpoint+='?'+('' if base else 'sha='+head+'&')+f'per_page=100&page={page}'
        result=api.get(endpoint)
        if base:
            batch=result['commits'];total=result['total_commits'];status=result['status']
        else:batch=result
        for item in batch:
            if item['sha'] not in seen:rows.append(item);seen.add(item['sha'])
        if (total is not None and len(rows)>=total) or len(batch)<100:break
        page+=1
    if total is not None and len(rows)!=total:raise ValueError('Incomplete paginated history: '+repository)
    return {'base':base,'head':head,'status':status,'commits':rows if base else list(reversed(rows))}


def markdown(text):
    return re.sub(r'([\\`*_{}\[\]<>])',r'\\\1',text).replace('\r',' ').replace('\n',' ')


def identities(commit):
    author=commit.get('author') or {}
    result={('@'+author['login']) if author.get('login') else markdown(commit['commit']['author'].get('name','Unknown author'))}
    for name,email in re.findall(r'^Co-authored-by:\s*(.*?)\s*<([^>]+)>\s*$',commit['commit']['message'],re.MULTILINE|re.IGNORECASE):
        match=re.fullmatch(r'(?:[0-9]+\+)?([A-Za-z0-9-]+)@users\.noreply\.github\.com',email)
        result.add('@'+match[1] if match else markdown(name))
    return result


def changelog(api,source_api,repository,lock,candidate,previous=None):
    old=None
    if previous:
        assets=previous.get('assets',[])
        matches=[a for a in assets if a['name']=='suite.lock.json']
        if len(matches)!=1:raise ValueError('Previous stable release lacks a unique Suite lock; refusing an incomplete changelog')
        old=json.loads(api.read_asset(repository,matches[0]['id']))
        # Published pre-v1.1.0 locks predate mandatory DSL source declarations.
        # This compatibility mode is for the historical changelog base only.
        mf.validate(old,locked=True,historical_receipt=True)
        if old['version']!=previous['tag_name'] or mf.versions(old['version'])['prerelease']:
            raise ValueError('Previous stable release lock does not match its tag')
    records=[];contributors=set()
    suite_base=old['suite_commit'] if old else None
    definitions=[('suite',repository,lock['suite_commit'],suite_base,api)]
    for key,entry in sorted(lock['components'].items()):
        previous_entry=old['components'].get(key) if old else None
        base=previous_entry['commit'] if previous_entry and previous_entry['repository']==entry['repository'] else None
        definitions.append((key,entry['repository'],entry['commit'],base,source_api))
    text=['# MarketForge Suite '+lock['version'],'','Promoted from '+candidate['version']+'.','']
    for key,repo,head,base,client in definitions:
        record={'component':key,'repository':repo,**commits(client,repo,head,base)}
        record['commits']=[{'sha':c['sha'],'subject':c['commit']['message'].splitlines()[0],
                            'date':c['commit']['author'].get('date'),'authors':sorted(identities(c))} for c in record['commits']]
        records.append(record)
        text+=['## '+key+' — '+repo,'',f'`{head}` — {record["status"]}; {len(record["commits"])} commits.','']
        if base:text+=['[Compare sources](https://github.com/'+repo+'/compare/'+base+'...'+head+')','']
        for commit in record['commits']:
            authors=commit['authors'];contributors.update(authors)
            subject=markdown(commit['subject'])
            text.append('- [`'+commit['sha'][:12]+'`](https://github.com/'+repo+'/commit/'+commit['sha']+') '+subject+' — '+', '.join(sorted(authors)))
        text.append('')
    text+=['## Contributors','',', '.join(sorted(contributors)) or 'No new source commits.','','## External native baselines','']
    for name,entry in sorted(lock['dependencies'].items()):text.append('- '+name+': [`'+entry['commit']+'`](https://github.com/'+entry['repository']+'/commit/'+entry['commit']+')')
    return '\n'.join(text)+'\n',{'version':lock['version'],'previous':previous['tag_name'] if previous else None,
                                 'candidate':candidate['version'],'repositories':records,'contributors':sorted(contributors)}


class Links(HTMLParser):
    def __init__(self):super().__init__();self.links=[]
    def handle_starttag(self,tag,attrs):
        if tag=='a':self.links.extend(value for name,value in attrs if name=='href')


def cpu_links(filenames):
    if not filenames:return {}
    page='https://download.pytorch.org/whl/cpu/torch/'
    with urllib.request.urlopen(page,timeout=90) as response:html=response.read().decode('utf-8')
    parser=Links();parser.feed(html);result={}
    for link in parser.links:
        url=urljoin(page,link);name=unquote(urlsplit(url).path.rsplit('/',1)[-1])
        if name in filenames:
            if urlsplit(url).scheme!='https' or urlsplit(url).hostname not in {'download.pytorch.org','download-r2.pytorch.org'}:
                raise ValueError('Unexpected official CPU wheel host')
            result[name]=url
    if set(result)!=set(filenames):raise ValueError('A validated CPU Torch wheel is no longer available in the official CPU index')
    return result


def normalize_wheel_text(name,data):
    # Checkout line endings also affect extensionless LICENSE/NOTICE files,
    # Jsonnet, shell scripts and other UTF-8 package data. Do not rely on a
    # suffix allowlist, and never normalize binary/control-containing members.
    binary_suffixes={'.bin','.dat','.pkl','.pickle','.onnx','.pt','.pth',
                     '.npy','.npz','.so','.dll','.pyd','.dylib','.exe','.pyc',
                     '.zip','.gz','.xz','.tar','.7z','.pdf','.png','.jpg',
                     '.jpeg','.gif','.ico','.webp','.woff','.woff2','.ttf'}
    if Path(name).suffix.lower() in binary_suffixes or b'\r\n' not in data:
        return data
    try:
        text=data.decode('utf-8',errors='strict')
    except UnicodeDecodeError:
        return data
    if any(unicodedata.category(ch)=='Cc' and ch not in '\t\r\n\f' for ch in text):
        return data
    return data.replace(b'\r\n',b'\n')


def wheel_contents(file):
    with zipfile.ZipFile(file) as archive:
        # ZIP timestamps/order and backend generator text are not package content.
        names=[n for n in archive.namelist() if not n.endswith('/')]
        if len(names)!=len(set(names)):
            raise ValueError('Duplicate member in own release wheel: '+str(file))
        files={n:archive.read(n) for n in names if not n.endswith('.dist-info/RECORD')}
        for name,data in files.items():
            if name.endswith('.dist-info/WHEEL'):
                headers=email.parser.Parser().parsestr(data.decode('utf-8'))
                files[name]=json.dumps(sorted((key,value) for key,value in headers.items() if key.lower()!='generator')).encode()
            else:
                files[name]=normalize_wheel_text(name,data)
    return files


def wheel_differences(expected,actual,limit=12):
    import hashlib
    changed=[]
    for name in sorted(set(expected)|set(actual)):
        if name not in actual:
            changed.append('missing '+name)
        elif name not in expected:
            changed.append('unexpected '+name)
        elif expected[name]!=actual[name]:
            identity=lambda data: f'{len(data)} bytes, sha256={hashlib.sha256(data).hexdigest()}'
            changed.append(f'{name}: expected {identity(expected[name])}; actual {identity(actual[name])}')
    return changed[:limit]+([f'... {len(changed)-limit} more differing members'] if len(changed)>limit else [])


def python_assets(repository,lock,bundle,output,link_resolver=cpu_links):
    canonical=bundle/f'marketforge-python-{lock["build"]["linux_runner"]}-{lock["build"]["tool_python"]}-base'
    wheels=sorted((p for p in canonical.rglob('*.whl') if 'wheelhouse' not in p.relative_to(canonical).parts))
    if len(wheels)!=len(mf.PYTHON_COMPONENTS):raise ValueError('Canonical release Python cell must contain all own wheels')
    by_name={};reference={}
    for wheel in wheels:
        if not wheel.name.endswith('-py3-none-any.whl'):raise ValueError('Own release wheel is not universal')
        content=wheel_contents(wheel);metadata=[n for n in content if n.endswith('.dist-info/METADATA')]
        if len(metadata)!=1:raise ValueError('Invalid own release wheel')
        message=email.parser.Parser().parsestr(content[metadata[0]].decode('utf-8'))
        if message['Version']!=mf.versions(lock['version'])['python']:raise ValueError('Own wheel still has an RC version')
        name=message['Name'];by_name[name]=wheel;reference[wheel.name]=content
        shutil.copy2(wheel,output/wheel.name)
    if set(by_name)!=set(mf.PYTHON_COMPONENTS.values()):raise ValueError('Unexpected own Python distributions')
    inventory=mf.read(bundle/'python-dependencies.json');torch={};needed=set();torch_hashes={}
    wheel_errors=[]
    for runner in (lock['build']['linux_runner'],lock['build']['windows_runner']):
        for minor in lock['python']['supported_versions']:
            for profile in ('base','full'):
                cell=f'marketforge-python-{runner}-{minor}-{profile}';folder=bundle/cell
                found=[p for p in folder.rglob('*.whl') if 'wheelhouse' not in p.relative_to(folder).parts]
                if len(found)!=len(reference) or {p.name for p in found}!=set(reference):
                    raise ValueError('Python wheel set differs between cells: '+cell)
                for wheel in sorted(found):
                    differences=wheel_differences(reference[wheel.name],wheel_contents(wheel))
                    if differences:
                        wheel_errors.append(cell+' / '+wheel.name+':\n  '+'\n  '.join(differences))
                summary=mf.read(next(folder.rglob('summary.json')))
                if any(name.lower()=='torch' for name in inventory[cell]) and lock['python']['torch']['variant']=='cpu':
                    detail=summary.get('torch',{})
                    if detail.get('variant')!='cpu' or not detail.get('wheel'):raise ValueError('Missing validated CPU wheel identity: '+cell)
                    installation=list(folder.rglob('installation.json'))
                    if len(installation)!=1:raise ValueError('Missing CPU wheel installation report: '+cell)
                    records=[x for x in mf.read(installation[0])['install'] if x['metadata']['name'].lower()=='torch']
                    if len(records)!=1:raise ValueError('Missing unique installed CPU Torch record: '+cell)
                    digest=records[0]['download_info']['archive_info']['hashes']['sha256']
                    if not re.fullmatch(r'[0-9a-f]{64}',digest):raise ValueError('Invalid CPU Torch wheel hash')
                    if detail['wheel'] in torch_hashes and torch_hashes[detail['wheel']]!=digest:raise ValueError('CPU wheel contents differ between build cells')
                    torch_hashes[detail['wheel']]=digest
                    torch[cell]=detail['wheel'];needed.add(detail['wheel'])
    if wheel_errors:
        raise ValueError('Universal Python package content differs between cells:\n'+'\n'.join(wheel_errors))
    urls=link_resolver(needed)
    for name,digest in torch_hashes.items():
        fragment=urlsplit(urls[name]).fragment
        if fragment and fragment!='sha256='+digest:raise ValueError('Official CPU wheel differs from validated wheel: '+name)
        urls[name]=urls[name].split('#',1)[0]+'#sha256='+digest
    base_url='https://github.com/'+repository+'/releases/download/'+lock['version']+'/'
    for profile in ('base','full'):
        remote=['# MarketForge '+lock['version']+' — '+profile,'# Standard CPython x64; use a fresh venv.','--only-binary=:all:']
        local=remote+['# Download all own .whl assets with gh first; run pip from that directory.','--find-links .']
        # Unconditional own requirements let Requires-Python reject unsupported minors.
        for name,wheel in sorted(by_name.items()):
            url=base_url+quote(wheel.name)+'#sha256='+mf.file_sha256(wheel)
            remote.append(name+' @ '+url)
            local.append(name+'=='+mf.versions(lock['version'])['python'])
        for runner in (lock['build']['linux_runner'],lock['build']['windows_runner']):
            windows=runner==lock['build']['windows_runner']
            for minor in lock['python']['supported_versions']:
                cell=f'marketforge-python-{runner}-{minor}-{profile}'
                marker=f'python_version == "{minor}" and sys_platform == "'+('win32' if windows else 'linux')+'"'
                marker+=' and (platform_machine == "AMD64" or platform_machine == "x86_64") and implementation_name == "cpython"'
                for key,name in mf.PYTHON_COMPONENTS.items():
                    entry=lock['components'][key]
                    extras=mf.selected_profile(entry,profile,windows,component=lock['python'].get('profile_source')=='component')
                    if not extras:continue
                    requirement=name+'['+','.join(extras)+']'
                    wheel=by_name[name];url=base_url+quote(wheel.name)+'#sha256='+mf.file_sha256(wheel)
                    remote.append(requirement+' @ '+url+' ; '+marker)
                    local.append(requirement+'=='+mf.versions(lock['version'])['python']+' ; '+marker)
                for name,version in sorted(inventory[cell].items()):
                    if name in by_name or name.lower()=='pip':continue
                    line=('torch @ '+urls[torch[cell]]) if name.lower()=='torch' and cell in torch else name+'=='+version
                    remote.append(line+' ; '+marker);local.append(line+' ; '+marker)
        (output/f'marketforge-python-{profile}.txt').write_text('\n'.join(remote)+'\n',encoding='utf-8')
        (output/f'marketforge-python-{profile}-local.txt').write_text('\n'.join(local)+'\n',encoding='utf-8')


def asset_manifest(lock,output):
    # The checksum file covers all payloads; the JSON asset plan also covers it.
    files=sorted(p for p in output.iterdir() if p.is_file())
    (output/'SHA256SUMS.txt').write_text(''.join(mf.file_sha256(p)+'  '+p.name+'\n' for p in files),encoding='utf-8')
    mf.write(output/'release-assets.json',{'version':lock['version'],'lock_digest':mf.digest(lock),
            'assets':{p.name:{'sha256':mf.file_sha256(p),'size':p.stat().st_size} for p in output.iterdir() if p.is_file()}})


def generate(api,source_api,repository,lock,candidate,bundle,output):
    previous=api.get(f'repos/{repository}/releases/latest',missing=True)
    if previous and previous['tag_name']==lock['version']:raise ValueError('Stable release already exists; publish will not rebuild notes')
    full,changes=changelog(api,source_api,repository,lock,candidate,previous)
    (output/'CHANGELOG.md').write_text(full,encoding='utf-8');mf.write(output/'release-changes.json',changes)
    request={'tag_name':lock['version'],'target_commitish':lock['suite_commit'],'configuration_file_path':'.github/release.yml'}
    if previous:request['previous_tag_name']=previous['tag_name']
    generated=api.post(f'repos/{repository}/releases/generate-notes',request)['body']
    (output/'GITHUB_NOTES.md').write_text(generated+'\n',encoding='utf-8')
    python_assets(repository,lock,bundle,output)
    header='# MarketForge Suite '+lock['version']+'\n\nPromoted from **'+candidate['version']+'** using its recorded source SHAs and dependency versions.\n\n'
    header+='Windows Setup, Ubuntu DEB, runtime/SDK ZIPs, own wheels, source lock and checksums are attached.\n\n'
    header+='Python: install into a fresh venv with `pip install -r marketforge-python-base-local.txt` after downloading the wheels and requirements with `gh release download`. See `INSTALL.md`.\n\n'
    notes=header+generated+'\n\n'+full
    if len(notes.encode('utf-8'))>90000:
        notes=header+'[All commits and contributors](https://github.com/'+repository+'/releases/download/'+lock['version']+'/CHANGELOG.md)\n\n'+generated[:20000]
        notes+='\n\nThe complete GitHub-generated notes are attached as GITHUB_NOTES.md.\n'
    (output/'RELEASE_NOTES.md').write_text(notes,encoding='utf-8')
    install='''# MarketForge Python release installation

Use standard CPython x64 in the supported corridor and a fresh venv.
Existing system Python is reused; no embedded runtime is supplied.

For a private repository, authenticate GitHub CLI, then download the release:

```bash
gh release download VERSION --repo REPOSITORY --pattern '*.whl' --pattern 'marketforge-python-*.txt' --dir marketforge-python
cd marketforge-python
python3 -m venv .venv
.venv/bin/python -m pip install -r marketforge-python-base-local.txt
```

On Windows, use `py -3.14 -m venv .venv` (or another supported minor) and
`.venv\\Scripts\\python.exe -m pip install -r marketforge-python-base-local.txt`.
For declared optional extras, select `marketforge-python-full-local.txt`.
The current working directory must contain the downloaded own wheels.
External dependencies use PyPI; CPU Torch uses its exact official CPU wheel URL.
Do not put tokens into requirements files or URLs.

For a public repository, pip may also read the remote requirements directly:

```bash
python -m pip install -r BASE_URLmarketforge-python-base.txt
```

Windows Setup and Ubuntu DEB provide the normal application installation;
these requirements are the standalone Python-wheel installation path.
'''.replace('VERSION',lock['version']).replace('REPOSITORY',repository).replace('BASE_URL','https://github.com/'+repository+'/releases/download/'+lock['version']+'/')
    (output/'INSTALL.md').write_text(install,encoding='utf-8')
    asset_manifest(lock,output)
