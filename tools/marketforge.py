#!/usr/bin/env python3
"""MarketForge's single manifest, checkout lock and artifact assembly contract.

No version/ref inputs are accepted by workflows. Bootstrap refs in suite.json
are frozen once before matrices run; builders consume that exact lock.
"""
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

ROOT = Path(__file__).resolve().parents[1]
PYTHON_COMPONENTS = {
    'common_py': 'mt5-trading-common',
    'models_py': 'mt5-trading-models',
    'pipeline_py': 'mt5-trading-pipeline',
    'research_py': 'mt5-trading-research',
    'orchestrator_py': 'mt5-trading-orchestrator',
}
COMPONENTS = set(PYTHON_COMPONENTS) | {'common_cpp', 'inference_cpp', 'simulator_cpp', 'ea_cpp'}
SHA = re.compile(r'[0-9a-f]{40}')
REPO = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')
VERSION = re.compile(r'v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-rc([1-9][0-9]*))?')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def versions(text):
    match = VERSION.fullmatch(text)
    if not match:
        raise ValueError('version must be a full string: v1.0.0 or v1.0.0-rc1')
    major, minor, patch, rc = match.groups()
    numeric = '.'.join([major, minor, patch])
    return {'display': text, 'python': numeric + ('rc' + rc if rc else ''),
            'numeric': numeric, 'windows': ','.join([major, minor, patch, '0']),
            'prerelease': bool(rc)}


def validate(value, locked=False):
    if value.get('schema') != 1 or value.get('product') != 'MarketForge Suite':
        raise ValueError('Expected MarketForge Suite manifest schema 1')
    versions(value.get('version', ''))
    if set(value.get('components', {})) != COMPONENTS:
        raise ValueError('Manifest must contain all nine Python/C++ components')
    paths = set()
    for key, entry in value['components'].items():
        if entry.get('kind') != ('python' if key.endswith('_py') else 'cpp') or not REPO.fullmatch(entry.get('repository', '')):
            raise ValueError('Invalid component kind/repository: ' + key)
        path = entry.get('path', '')
        if not path or not re.fullmatch(r'[A-Za-z0-9_./-]+', path) or '\\' in path or Path(path).is_absolute() or '..' in Path(path).parts or path in paths or path.startswith('.'):
            raise ValueError('Invalid/duplicate checkout path: ' + key)
        paths.add(path)
        for previous in paths - {path}:
            if Path(path).is_relative_to(previous) or Path(previous).is_relative_to(path):
                raise ValueError('Checkout paths must not overlap')
        if locked or 'commit' in entry:
            if not SHA.fullmatch(entry.get('commit', '')):
                raise ValueError('Missing full commit SHA: ' + key)
        elif not isinstance(entry.get('ref'), str) or not entry['ref'].strip() or any(c in entry['ref'] for c in '\r\n'):
            raise ValueError('Missing ref/commit: ' + key)
    dsl = value.get('dsl_sources')
    if not isinstance(dsl, dict) or set(dsl) != {'models', 'orchestrations'}:
        raise ValueError('Manifest must declare both DSL source repositories')
    for name, entry in dsl.items():
        if not isinstance(entry, dict) or set(entry) != ({'repository', 'path', 'commit'} if locked else
                ({'repository', 'path', 'commit'} if 'commit' in entry else {'repository', 'path', 'ref'})):
            raise ValueError('Invalid DSL source definition: ' + name)
        if not REPO.fullmatch(entry['repository']):
            raise ValueError('Invalid DSL repository: ' + name)
        path = entry['path']
        if not isinstance(path, str) or not re.fullmatch(r'[A-Za-z0-9_./-]+', path) or path.startswith('.') or Path(path).is_absolute() or '..' in Path(path).parts or path in paths:
            raise ValueError('Invalid/duplicate DSL checkout path: ' + name)
        for previous in paths:
            if Path(path).is_relative_to(previous) or Path(previous).is_relative_to(path):
                raise ValueError('Overlapping DSL checkout paths')
        paths.add(path)
        if locked or 'commit' in entry:
            if not SHA.fullmatch(entry.get('commit', '')):
                raise ValueError('Invalid DSL source SHA: ' + name)
        elif not isinstance(entry.get('ref'), str) or not entry['ref'].strip() or any(c in entry['ref'] for c in '\r\n'):
            raise ValueError('Missing DSL source ref: ' + name)
    if set(value.get('dependencies', {})) != {'vcpkg', 'lightgbm'}:
        raise ValueError('Missing native dependency baseline')
    for name, entry in value['dependencies'].items():
        if not REPO.fullmatch(entry.get('repository', '')) or not SHA.fullmatch(entry.get('commit', '')):
            raise ValueError('Dependency must have repository/full SHA: ' + name)
    supported = value['python']['supported_versions']
    if not supported or any(not isinstance(v, str) or not re.fullmatch(r'3\.(1[2-9]|[2-9][0-9])', v) for v in supported):
        raise ValueError('Python supported_versions must be strings, starting at 3.12')
    numbers = [int(v.split('.')[1]) for v in supported]
    if numbers != list(range(min(numbers), max(numbers)+1)):
        raise ValueError('Python support corridor must be sorted, unique and contiguous')
    if value['python'].get('profiles') != ['base', 'full']:
        raise ValueError('Both base and full profiles are required')
    build = value['build']
    if not re.fullmatch(r'ubuntu-\d+\.\d+', build['linux_runner']) or not re.fullmatch(r'windows-\d+', build['windows_runner']):
        raise ValueError('Use explicit hosted-runner labels, not latest')
    if build['tool_python'] not in supported:
        raise ValueError('Build-tool Python must be in the support corridor')
    if not isinstance(build['artifact_retention_days'], int) or not 1 <= build['artifact_retention_days'] <= 90:
        raise ValueError('Invalid artifact retention')
    if locked and not SHA.fullmatch(value.get('suite_commit', '')):
        raise ValueError('Lock must pin the Suite/build recipe commit')
    qt=build.get('qt',{})
    if not re.fullmatch(r'6\.[0-9]+\.[0-9]+',qt.get('version','')) or not re.fullmatch(r'[0-9]+\.[0-9]+\.[0-9]+',qt.get('aqtinstall','')):
        raise ValueError('build.qt must pin Qt 6 and aqtinstall versions')
    verification=value.get('verification',{})
    if not isinstance(verification,dict) or set(verification)-{'upgrade_from'}:
        raise ValueError('verification supports only upgrade_from')
    previous=verification.get('upgrade_from')
    if previous is not None:
        if not isinstance(previous,str):raise ValueError('verification.upgrade_from must be a version string or null')
        old=versions(previous); current=versions(value['version'])
        if old['prerelease'] or tuple(map(int,old['numeric'].split('.'))) >= tuple(map(int,current['numeric'].split('.'))):
            raise ValueError('verification.upgrade_from must be an older stable Suite version')
    return value


def freeze(value, suite_commit, resolver):
    lock = copy.deepcopy(validate(value))
    if not SHA.fullmatch(suite_commit):
        raise ValueError('Suite commit must be a full SHA')
    lock['suite_commit'] = suite_commit
    for entry in [*lock['components'].values(), *lock['dsl_sources'].values()]:
        commit = entry.get('commit') or resolver(entry['repository'], entry['ref'])
        if not SHA.fullmatch(commit):
            raise ValueError('Resolver did not return a full SHA')
        entry['commit'] = commit
        entry.pop('ref', None)
    return validate(lock, locked=True)


def outputs(lock):
    result = {'version': lock['version'], 'retention': str(lock['build']['artifact_retention_days']),
              'suite_commit': lock['suite_commit'], 'tool_python': lock['build']['tool_python'], 'lock_digest': digest(lock), 'qt_version': lock['build']['qt']['version']}
    result.update({k:lock['build'][k] for k in ('linux_runner','windows_runner')})
    systems = [lock['build']['linux_runner'], lock['build']['windows_runner']]
    result['python_matrix'] = json.dumps({'os': systems, 'python': lock['python']['supported_versions'], 'profile': lock['python']['profiles']})
    result['cpp_matrix'] = json.dumps({'os': systems})
    result['package_matrix'] = json.dumps({'include':[{'os':systems[0],'platform':'linux'},{'os':systems[1],'platform':'windows'}]})
    for key, entry in lock['dsl_sources'].items():
        result['dsl_' + key + '_repository'] = entry['repository']
        result['dsl_' + key + '_ref'] = entry['commit']
        result['dsl_' + key + '_path'] = entry['path']
    for key, entry in lock['components'].items():
        result[key + '_repository'] = entry['repository']; result[key + '_ref'] = entry['commit']; result[key + '_path'] = entry['path']
    for key, entry in lock['dependencies'].items():
        result[key + '_repository'] = entry['repository']; result[key + '_ref'] = entry['commit']
    if os.environ.get('GITHUB_OUTPUT'):
        with Path(os.environ['GITHUB_OUTPUT']).open('a', encoding='utf-8') as stream:
            for key, value in result.items(): stream.write(key + '=' + value + '\n')
    return result


def source_path(source,directory,path_module=os.path):
    """Use a portable relative path when possible, absolute across Windows drives."""
    try:return path_module.relpath(source,directory)
    except ValueError:
        if path_module.splitdrive(source)[0].lower()!=path_module.splitdrive(directory)[0].lower():
            return path_module.abspath(source)
        raise


def render(lock, directory):
    directory = Path(directory).resolve()
    py = {k: v for k, v in lock['python'].items() if k not in {'supported_versions', 'profiles'}}
    py['suite_version'] = lock['version']
    py['expected_python_version'] = versions(lock['version'])['python']
    py['lock_digest'] = digest(lock)
    py['dependency_locks'] = lock.get('python_dependencies', {})
    py['runners'] = {'linux': lock['build']['linux_runner'], 'win32': lock['build']['windows_runner']}
    py['projects'] = []
    for key in PYTHON_COMPONENTS:
        entry = lock['components'][key]
        py['projects'].append({k: v for k, v in entry.items() if k in {'extras', 'windows_extras'}} | {'path': source_path(ROOT / entry['path'], directory)})
    write(directory / 'python.json', py)
    write(directory / 'cpp.json', cpp_config(lock))


def cpp_config(value):
    return {'schema': 1, 'sources': {key: {'repository': value['components'][key + '_cpp']['repository'],
            'ref': value['components'][key + '_cpp'].get('commit', value['components'][key + '_cpp'].get('ref')),
            'path': value['components'][key + '_cpp']['path']}
            for key in ('common', 'inference', 'simulator', 'ea')},
            'dependencies': {key: entry['commit'] for key, entry in value['dependencies'].items()}}


def gh_json(arguments):
    return json.loads(subprocess.check_output(['gh', 'api', *arguments], text=True, encoding='utf-8'))



def verify_dsl_archive(path):
    """Load the sibling stdlib-only verifier under isolated Python (-I)."""
    spec = importlib.util.spec_from_file_location('marketforge_dsl_packaging', ROOT / 'tools' / 'package_dsl_release.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        return module.verify_archive(path)
    except module.PackagingError as exc:
        raise ValueError(f'Invalid DSL release archive content: {exc}') from exc


def verify_dsl_attestation(lock, folder):
    """Recheck P34 lock/compiler/runtime/source identity at the assembly boundary."""
    spec = importlib.util.spec_from_file_location('marketforge_dsl_attestation', ROOT / 'tools' / 'dsl_build_attestation.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    archive = Path(folder) / f"marketforge-{lock['version']}-dsl-configurations.zip"
    return module.verify(lock, digest(lock), archive, Path(folder) / 'dsl-python-runtime.json',
                         Path(folder) / 'dsl-build-attestation.json')


def collect(lock, artifacts, destination):
    """Require every success cell and version report before assembling a Suite."""
    artifacts, destination = Path(artifacts), Path(destination)
    if destination.exists(): raise ValueError('Use a new Suite output directory')
    expected = ['marketforge-cpp-' + os_name for os_name in (lock['build']['linux_runner'], lock['build']['windows_runner'])]
    expected += ['marketforge-python-' + os_name + '-' + py + '-' + profile
                 for os_name in (lock['build']['linux_runner'], lock['build']['windows_runner'])
                 for py in lock['python']['supported_versions'] for profile in lock['python']['profiles']]
    expected += ['marketforge-dsl']
    expected += ['marketforge-installers-' + os_name for os_name in (lock['build']['linux_runner'], lock['build']['windows_runner'])]
    expected += ['marketforge-validation-' + os_name for os_name in (lock['build']['linux_runner'], lock['build']['windows_runner'])]
    inventories = {}
    for name in expected:
        folder = artifacts / name
        summaries = list(folder.rglob('summary.json'))
        if len(summaries) != 1 or not read(summaries[0]).get('success'):
            raise ValueError('Missing/failed build cell: ' + name)
        reports = list(folder.rglob('marketforge-versions.json'))
        if len(reports) != 1 or read(reports[0]).get('version') != lock['version'] or read(reports[0]).get('lock_digest') != digest(lock):
            raise ValueError('Wrong version/baseline: ' + name)
        if name.startswith('marketforge-validation-'):
            evidence=read(folder/'installation.json')
            required={'fresh_install','native','python','reinstall','uninstall','data_preserved'}
            if evidence.get('lock_digest')!=digest(lock) or evidence.get('version')!=lock['version'] or any(evidence.get('checks',{}).get(k) is not True for k in required):
                raise ValueError('Incomplete installation verification: '+name)
            previous=lock.get('verification',{}).get('upgrade_from')
            if evidence.get('upgrade_from')!=previous or (previous and evidence.get('checks',{}).get('upgrade') is not True):
                raise ValueError('Missing required upgrade verification: '+name)
        if name == 'marketforge-dsl':
            dsl_archive = folder / f"marketforge-{lock['version']}-dsl-configurations.zip"
            report = read(folder / 'summary.json')
            if (report.get('version') != lock['version'] or report.get('lock_digest') != digest(lock)
                    or report.get('configuration_count') != 32 or not dsl_archive.is_file()):
                raise ValueError('Missing/invalid DSL release identity')
            verified = verify_dsl_archive(dsl_archive)
            verify_dsl_attestation(lock, folder)
            if verified['sha256'] != report.get('sha256'):
                raise ValueError('Missing/invalid DSL release archive checksum')
        if name.startswith('marketforge-python'):
            environment = list(folder.rglob('environment.json'))
            if len(environment) != 1: raise ValueError('Missing dependency inventory: ' + name)
            inventories[name] = {x['metadata']['name']: x['metadata']['version'] for x in read(environment[0])['installed'] if x['metadata']['name'].lower() != 'pip'}
    destination.mkdir(parents=True)
    for name in expected: shutil.copytree(artifacts / name, destination / name)
    write(destination / 'suite.lock.json', lock)
    write(destination / 'python-dependencies.json', inventories)
    write(destination / 'summary.json', {'success': True, 'version': lock['version'], 'lock_digest': digest(lock), 'cells': expected})
    write(destination / 'SHA256SUMS.json', {p.relative_to(destination).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
          for p in sorted(destination.rglob('*')) if p.is_file()})


def existing_candidate(version, repository):
    # A fine-grained source token need not include the Suite repository.
    environment = os.environ.copy()
    if environment.get('MF_SUITE_TOKEN'): environment['GH_TOKEN'] = environment['MF_SUITE_TOKEN']
    result = subprocess.run(['gh', 'api', f'repos/{repository}/contents/candidates/{version}.json?ref=marketforge-candidates'],
                            capture_output=True, text=True, encoding='utf-8', env=environment)
    if result.returncode == 0: return json.loads(base64.b64decode(json.loads(result.stdout)['content']))
    if 'HTTP 404' in result.stderr: return None
    raise RuntimeError('Cannot inspect candidate baseline: ' + result.stderr)


def record_candidate(lock, repository, dependencies):
    """Persist a small successful baseline, never overwrite a different RC."""
    if not versions(lock['version'])['prerelease']:
        raise ValueError('Only RC versions are recorded as candidates; use Release Suite for stable publication')
    branch = 'marketforge-candidates'
    try:
        gh_json([f'repos/{repository}/git/ref/heads/{branch}'])
    except subprocess.CalledProcessError:
        # API errors other than a missing branch will still fail the following write.
        gh_json([f'repos/{repository}/git/refs', '-X', 'POST', '-f', 'ref=refs/heads/' + branch, '-f', 'sha=' + lock['suite_commit']])
    lock = {**lock, 'python_dependencies': dependencies}
    path = f'repos/{repository}/contents/candidates/{lock["version"]}.json'
    exists = subprocess.run(['gh', 'api', path + '?ref=' + branch], capture_output=True, text=True, encoding='utf-8')
    if exists.returncode == 0:
        previous = json.loads(base64.b64decode(json.loads(exists.stdout)['content']))
        if previous != lock: raise ValueError('RC already records a different baseline; increment version in suite.json')
        return
    payload = base64.b64encode((json.dumps(lock, indent=2, sort_keys=True)+'\n').encode()).decode()
    gh_json([path, '-X', 'PUT', '-f', 'branch=' + branch, '-f', 'message=Record MarketForge ' + lock['version'], '-f', 'content=' + payload])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['validate', 'freeze', 'plan', 'prepare', 'collect', 'record'])
    parser.add_argument('--manifest', type=Path, default=ROOT / 'suite.json')
    parser.add_argument('--lock', type=Path, default=ROOT / '.marketforge/lock.json')
    parser.add_argument('--scope', choices=['python', 'cpp', 'all'], default='all')
    parser.add_argument('--output', type=Path, default=ROOT / 'suite-validation')
    parser.add_argument('--artifacts', type=Path)
    args = parser.parse_args()
    if args.command == 'validate': validate(read(args.manifest)); return
    if args.command == 'freeze':
        if subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'], cwd=ROOT, text=True).strip():
            raise ValueError('Commit Suite changes before freezing a reproducible baseline')
        sha = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
        value = freeze(read(args.manifest), sha, lambda repo, ref: gh_json([f'repos/{repo}/commits/{quote(ref, safe="")}'])['sha'])
        if os.environ.get('GITHUB_REPOSITORY'):
            previous = existing_candidate(value['version'], os.environ['GITHUB_REPOSITORY'])
            if previous:
                if {k:v for k,v in previous.items() if k != 'python_dependencies'} != {k:v for k,v in value.items() if k != 'python_dependencies'}:
                    raise ValueError('RC version already identifies another baseline; change version in suite.json')
                value = validate(previous, locked=True)
        write(args.lock, value)
    value = validate(read(args.lock), locked=True)
    actual_suite = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    if actual_suite != value['suite_commit']:
        raise ValueError('Lock belongs to another Suite/build-recipe commit')
    if args.command in {'freeze', 'plan'}:
        outputs(value); render(value, args.lock.parent)
    elif args.command == 'prepare':
        # Explicit import works under python -I and in file-based unit loaders.
        import importlib.util
        spec = importlib.util.spec_from_file_location('marketforge_versioning', ROOT / 'tools/marketforge_versioning.py')
        module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        module.prepare(value, ROOT, args.scope)
    elif args.command == 'collect':
        if args.artifacts is None: parser.error('--artifacts is required')
        collect(value, args.artifacts, args.output)
    elif args.command == 'record': record_candidate(value, os.environ['GITHUB_REPOSITORY'], read(args.output / 'python-dependencies.json'))


if __name__ == '__main__': main()
