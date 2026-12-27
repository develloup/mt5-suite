"""Build the private Dukascopy CLI tree at packaging time, never at user startup."""
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import subprocess
import tarfile
import tempfile
import zipfile


REGISTRY='https://registry.npmjs.org/'


def write_json(path,value):
    path.write_bytes(canonical_bytes(value))


def canonical_bytes(value):
    return (json.dumps(value,indent=2,sort_keys=True)+'\n').encode('utf-8')


def checksum(value):
    return hashlib.sha256(canonical_bytes(value)).hexdigest()


def npm_tree(archive,spec,destination):
    """Extract the build-only npm implementation from the already pinned Node archive."""
    top=spec['executable_member'].split('/')[0]
    prefix=top+('/node_modules/npm/' if spec['platform']=='windows' else '/lib/node_modules/npm/')
    seen=set()
    def target(name,regular,link,is_dir):
        if not name.startswith(prefix):return None
        relative=name[len(prefix):]
        if not relative:return None
        parts=PurePosixPath(relative).parts
        if not parts or relative.startswith('/') or '..' in parts or '\\' in relative or ':' in relative:
            raise ValueError('Unsafe npm archive member: '+name)
        # npm's own .bin wrappers are unnecessary when invoking npm-cli.js
        # directly and must not introduce symlinks or CMD launchers.
        if '.bin' in parts:return None
        if is_dir:return None
        if not regular or link:raise ValueError('Invalid npm archive member: '+name)
        path=destination.joinpath(*parts)
        key=relative.casefold() if spec['platform']=='windows' else relative
        if key in seen:raise ValueError('Duplicate npm archive member: '+name)
        seen.add(key);path.parent.mkdir(parents=True,exist_ok=True)
        return path
    if spec['platform']=='windows':
        with zipfile.ZipFile(archive) as source:
            for info in source.infolist():
                mode=stat.S_IFMT(info.external_attr>>16)
                path=target(info.filename,mode in (0,stat.S_IFREG),mode==stat.S_IFLNK,info.is_dir())
                if path is not None:
                    with source.open(info) as member,path.open('xb') as output:shutil.copyfileobj(member,output)
    else:
        with tarfile.open(archive,'r:xz') as source:
            for info in source:
                path=target(info.name,info.isreg(),info.issym() or info.islnk(),info.isdir())
                if path is not None:
                    with source.extractfile(info) as member,path.open('xb') as output:shutil.copyfileobj(member,output)
    cli=destination/'bin/npm-cli.js'
    if not cli.is_file():raise ValueError('Pinned Node archive does not contain npm-cli.js')
    return cli


def verify_lock(path,version):
    return validate_package_lock(json.loads(path.read_text(encoding='utf-8')),version)


def validate_package_lock(lock,version):
    if not isinstance(lock,dict) or not isinstance(lock.get('packages'),dict):
        raise ValueError('Invalid Dukascopy package lock')
    packages=lock['packages']
    root=packages.get('',{})
    if not isinstance(root,dict) or lock.get('lockfileVersion')!=3 or root.get('dependencies')!={'dukascopy-node':version}:
        raise ValueError('Invalid Dukascopy package-lock.json root')
    top=packages.get('node_modules/dukascopy-node')
    if not isinstance(top,dict) or top.get('version')!=version:
        raise ValueError('Dukascopy package-lock.json version mismatch')
    for name,value in packages.items():
        if not name:continue
        parts=PurePosixPath(name).parts
        if (not name.startswith('node_modules/') or '..' in parts or '\\' in name or ':' in name
                or PurePosixPath(name).as_posix()!=name or not isinstance(value,dict)
                or not isinstance(value.get('version'),str) or not value['version']
                or value.get('link') or value.get('dev')
                or not isinstance(value.get('resolved'),str) or not value['resolved'].startswith(REGISTRY)
                or not isinstance(value.get('integrity'),str)
                or not re.fullmatch(r'sha512-[A-Za-z0-9+/=]+',value['integrity'])):
            raise ValueError('Unpinned or non-registry Dukascopy dependency: '+name)
        try:
            if len(base64.b64decode(value['integrity'][7:],validate=True))!=64:
                raise ValueError('Invalid SHA-512')
        except ValueError as exc:
            raise ValueError('Invalid npm integrity: '+name) from exc
    return lock


def make_record(lock,version):
    validate_package_lock(lock,version)
    return {'package':'dukascopy-node@'+version,'package_lock_sha256':checksum(lock),
            'package_lock':lock}


def validate_record(record,version):
    if not isinstance(record,dict) or set(record)!={'package','package_lock_sha256','package_lock'}:
        raise ValueError('Invalid frozen Dukascopy lock record')
    if record!=make_record(record['package_lock'],version):
        raise ValueError('Frozen Dukascopy lock identity/checksum mismatch')
    return record


def project_file(project,version):
    write_json(project/'package.json',{'name':'marketforge-dukascopy-runtime','private':True,
                                     'version':'1.0.0','dependencies':{'dukascopy-node':version}})


def resolve_lock(version,settings,node_runtime):
    """Controller only: resolve the dependency graph using pinned Linux Node/npm."""
    with tempfile.TemporaryDirectory(prefix='marketforge-npm-lock-') as tmp:
        build=Path(tmp);project=build/'project';project.mkdir()
        spec=node_runtime.archive_spec(settings,'linux')
        archive=build/spec['archive'];node_runtime.download(spec,archive)
        payload=build/'payload'
        node_runtime.stage(settings,payload,'linux',archive)
        node=payload/'runtime/node'/spec['executable_name']
        npm=npm_tree(archive,spec,build/'npm')
        project_file(project,version)
        run_npm(node,npm,project,build,['install','--package-lock-only','--lockfile-version=3'])
        return make_record(verify_lock(project/'package-lock.json',version),version)


def license_inventory(project,lock,node_runtime):
    """Keep actual shipped notices and record declared licenses; no legal inference."""
    packages={}
    for name,pinned in sorted(lock['packages'].items()):
        if not name:continue
        module=project.joinpath(*PurePosixPath(name).parts)
        if not module.exists():
            if not pinned.get('optional'):
                raise ValueError('Missing locked npm dependency: '+name)
            packages[name]={'version':pinned['version'],'installed':False}
            continue
        metadata=json.loads((module/'package.json').read_text(encoding='utf-8'))
        # npm records the actual package name for pinned registry aliases.
        expected_name=pinned.get('name',name.rsplit('node_modules/',1)[-1])
        if metadata.get('name')!=expected_name or metadata.get('version')!=pinned['version']:
            raise ValueError('Installed npm dependency version mismatch: '+name)
        notices={path.name:node_runtime.sha256(path) for path in sorted(module.iterdir())
                 if path.is_file() and path.name.upper().startswith(('LICENSE','LICENCE','COPYING','NOTICE'))}
        packages[name]={'version':pinned['version'],'installed':True,
                        'license':metadata.get('license'),'notice_files':notices,
                        'review_required':not bool(metadata.get('license') and notices)}
    return {'packages':packages}


def application_entry(project,version):
    module=(project/'node_modules/dukascopy-node').resolve(strict=True)
    if not module.is_relative_to(project.resolve()):
        raise ValueError('Dukascopy module escaped private runtime')
    metadata=json.loads((module/'package.json').read_text(encoding='utf-8'))
    if metadata.get('name')!='dukascopy-node' or metadata.get('version')!=version:
        raise ValueError('Installed Dukascopy version mismatch')
    value=metadata.get('bin')
    entry=value.get('dukascopy-node') if isinstance(value,dict) else value
    if not isinstance(entry,str) or not entry or Path(entry).is_absolute():
        raise ValueError('Missing Dukascopy executable entry point')
    cli=(module/entry).resolve(strict=True)
    if not cli.is_relative_to(module) or not cli.is_file():
        raise ValueError('Dukascopy CLI escaped its package')
    return cli


def run_npm(node,npm,project,build,args):
    env={key:value for key,value in os.environ.items()
         if not key.upper().startswith(('NODE_','NPM_'))}
    # Ignore machine-wide npm config and caches; invoke JS explicitly.
    userconfig=build/'user.npmrc';globalconfig=build/'global.npmrc'
    for path in (userconfig,globalconfig):path.touch()
    env['PATH']=str(node.parent)+(os.pathsep+str(Path(os.environ['SystemRoot'])/'System32')
                                 if os.name=='nt' else os.pathsep+'/usr/bin:/bin')
    command=[str(node),str(npm),*args,'--registry='+REGISTRY,'--userconfig='+str(userconfig),
             '--globalconfig='+str(globalconfig),'--cache='+str(build/'cache'),
             '--ignore-scripts','--no-audit','--no-fund','--omit=dev','--bin-links=false']
    subprocess.run(command,cwd=project,env=env,check=True,timeout=600,stdin=subprocess.DEVNULL)


def stage(version,payload,archive,spec,node_runtime,*,package_lock):
    """Install only the frozen controller lock; never resolve on packaging runners."""
    frozen=validate_record(package_lock,version)
    payload=payload.resolve()
    target=payload/'runtime/dukascopy'
    if target.exists() or target.is_symlink():raise ValueError('Dukascopy runtime destination already exists')
    if node_runtime.sha256(archive)!=spec['sha256']:
        raise ValueError('Node archive checksum mismatch before extracting npm')
    node=payload/'runtime/node'/spec['executable_name']
    with tempfile.TemporaryDirectory(prefix='.dukascopy-build-',dir=payload.parent) as tmp:
        build=Path(tmp);project=build/'project';project.mkdir()
        npm=npm_tree(archive,spec,build/'npm')
        project_file(project,version)
        lock_path=project/'package-lock.json'
        write_json(lock_path,frozen['package_lock'])
        before=frozen['package_lock_sha256']
        run_npm(node,npm,project,build,['ci'])
        if node_runtime.sha256(lock_path)!=before:
            raise ValueError('npm ci changed the selected package lock')
        cli=application_entry(project,version)
        for path in project.rglob('*'):
            if path.is_symlink() or (hasattr(path,'is_junction') and path.is_junction()):
                raise ValueError('Linked file in private Dukascopy package: '+str(path))
        # Verify the actual installed CLI can load its dependencies offline.
        env={key:value for key,value in os.environ.items() if not key.upper().startswith(('NODE_','NPM_'))}
        help_result=subprocess.run([str(node),str(cli),'--help'],cwd=project,env=env,check=True,
                                   capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=60)
        if '--instrument' not in help_result.stdout or '--date-from' not in help_result.stdout:
            raise ValueError('Bundled Dukascopy CLI help lacks expected arguments')
        licenses=license_inventory(project,frozen['package_lock'],node_runtime)
        write_json(project/'licenses.json',licenses)
        files={path.relative_to(project).as_posix():node_runtime.sha256(path)
               for path in sorted(project.rglob('*')) if path.is_file()}
        write_json(project/'SHA256SUMS.json',files)
        record={'package':'dukascopy-node@'+version,'entry':cli.relative_to(project).as_posix(),
                'package_lock_sha256':before,'package_lock_source':'suite-lock',
                'license_inventory_sha256':checksum(licenses),'file_inventory_sha256':checksum(files)}
        write_json(project/'runtime.json',record)
        project.rename(target)
    return record
