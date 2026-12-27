"""Stage the pinned, private Node.js x64 executable for an installer.

Only the executable and upstream license are redistributed. npm/npx and the
rest of the upstream SDK are build inputs, not public Suite commands.
"""
import hashlib
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile


def sha256(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def archive_spec(settings, platform):
    version=settings['version']
    if platform=='linux':
        prefix=f'node-v{version}-linux-x64'
        filename=prefix+'.tar.xz'
        executable='bin/node'
    elif platform=='windows':
        prefix=f'node-v{version}-win-x64'
        filename=prefix+'.zip'
        executable='node.exe'
    else:
        raise ValueError('Unsupported private Node.js platform: '+platform)
    return {
        'version':version,'platform':platform,'architecture':'x64',
        'archive':filename,'sha256':settings['sha256'][platform],
        'url':f'https://nodejs.org/dist/v{version}/{filename}',
        'executable_member':prefix+'/'+executable,'license_member':prefix+'/LICENSE',
        'executable_name':Path(executable).name,
    }


def download(spec, destination):
    # No "latest" URL, no machine-wide Node installer or package manager.
    with urllib.request.urlopen(spec['url'],timeout=120) as response, destination.open('xb') as stream:
        shutil.copyfileobj(response,stream)


def extract_runtime(archive, spec, destination):
    """Read only two explicit regular members; never extract the archive tree."""
    if sha256(archive)!=spec['sha256']:
        raise ValueError('Node.js archive SHA-256 mismatch: '+spec['archive'])
    wanted={spec['executable_member']:spec['executable_name'],spec['license_member']:'LICENSE'}
    if spec['platform']=='windows':
        with zipfile.ZipFile(archive) as source:
            for name,target in wanted.items():
                matches=[entry for entry in source.infolist() if entry.filename==name]
                if (len(matches)!=1 or matches[0].is_dir() or matches[0].file_size<=0
                        or stat.S_IFMT(matches[0].external_attr>>16) not in (0,stat.S_IFREG)):
                    raise ValueError('Missing, duplicate or invalid Node.js archive member: '+name)
                with source.open(matches[0]) as member,(destination/target).open('xb') as output:
                    shutil.copyfileobj(member,output)
    else:
        with tarfile.open(archive,mode='r:xz') as source:
            for name,target in wanted.items():
                matches=[entry for entry in source.getmembers() if entry.name==name]
                if len(matches)!=1 or not matches[0].isreg() or matches[0].size<=0:
                    raise ValueError('Missing, duplicate or invalid Node.js archive member: '+name)
                with source.extractfile(matches[0]) as member,(destination/target).open('xb') as output:
                    shutil.copyfileobj(member,output)
    executable=destination/spec['executable_name']
    executable.chmod(0o755)
    (destination/'LICENSE').chmod(0o644)
    return executable


def probe(executable, spec):
    """Prove the selected binary, not a Node executable from the runner PATH."""
    expected_platform='win32' if spec['platform']=='windows' else 'linux'
    if sys.platform!=expected_platform:
        raise ValueError('Private Node.js packaging requires its matching platform runner')
    env={key:value for key,value in os.environ.items()
         if not key.upper().startswith(('NODE_','NPM_'))}
    if expected_platform=='win32':
        system=Path(os.environ['SystemRoot'])
        env['PATH']=os.pathsep.join(map(str,(system/'System32',system)))
    else:
        env['PATH']='/usr/bin:/bin'
    result=subprocess.run([str(executable.resolve()),'-p',
                           'JSON.stringify({version:process.version,platform:process.platform,arch:process.arch})'],
                          cwd=executable.parent,env=env,check=True,capture_output=True,
                          text=True,encoding='utf-8',timeout=30)
    identity=json.loads(result.stdout)
    expected={'version':'v'+spec['version'],'platform':expected_platform,'arch':'x64'}
    if identity!=expected:
        raise ValueError('Private Node.js executable identity mismatch: '+repr(identity))
    return identity


def stage(settings, payload, platform, archive=None):
    """Verify and stage into runtime/node atomically, before payload inventory.

    archive can point to an existing upstream archive for offline packaging;
    it is subject to the same committed SHA-256 and executable checks.
    """
    spec=archive_spec(settings,platform)
    payload=payload.resolve()
    target=payload/'runtime/node'
    if target.exists() or target.is_symlink():
        raise ValueError('Private Node.js runtime destination already exists')
    target.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.TemporaryDirectory(prefix='.node-stage-',dir=target.parent) as tmp:
        folder=Path(tmp)
        if archive is None:
            archive=folder/spec['archive']
            download(spec,archive)
        else:
            archive=Path(archive).resolve(strict=True)
        staged=folder/'node'
        staged.mkdir()
        executable=extract_runtime(archive,spec,staged)
        identity=probe(executable,spec)
        record={
            'version':spec['version'],'platform':platform,'architecture':'x64',
            'archive':spec['archive'],'archive_sha256':spec['sha256'],'source':spec['url'],
            'executable':spec['executable_name'],'identity':identity,
            'files':{path.name:sha256(path) for path in sorted(staged.iterdir())},
        }
        (staged/'runtime.json').write_text(json.dumps(record,sort_keys=True,indent=2)+'\n',encoding='utf-8')
        staged.rename(target)
    return record
