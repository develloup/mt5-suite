"""One checkout-preparation adapter for Hatchling projects and CMake projects."""
import copy
import hashlib
import importlib.util
import json
from pathlib import Path
import re
import subprocess
import tomllib

spec = importlib.util.spec_from_file_location('marketforge', Path(__file__).with_name('marketforge.py'))
contract = importlib.util.module_from_spec(spec); spec.loader.exec_module(contract)


def toml_document(data):
    """Serialize parsed project metadata without regex-editing source code."""
    lines = []
    def scalar(value):
        if isinstance(value, str): return json.dumps(value, ensure_ascii=False)
        if isinstance(value, bool): return str(value).lower()
        if isinstance(value, (int, float)): return repr(value)
        if isinstance(value, list) and all(not isinstance(x, dict) for x in value):
            return '[' + ', '.join(scalar(x) for x in value) + ']'
        if isinstance(value, dict): return '{' + ', '.join(json.dumps(k) + ' = ' + scalar(v) for k, v in value.items()) + '}'
        raise ValueError('Unsupported TOML value: ' + repr(value))
    def table(values, path):
        if path: lines.append('[' + '.'.join(json.dumps(x) for x in path) + ']')
        for key, value in values.items():
            if not isinstance(value, dict) and not (isinstance(value, list) and value and isinstance(value[0], dict)):
                lines.append(json.dumps(key) + ' = ' + scalar(value))
        for key, value in values.items():
            if isinstance(value, dict): table(value, [*path, key])
            elif isinstance(value, list) and value and isinstance(value[0], dict):
                for item in value:
                    lines.append('[[' + '.'.join(json.dumps(x) for x in [*path, key]) + ']]')
                    for k, v in item.items(): lines.append(json.dumps(k) + ' = ' + scalar(v))
    table(data, [])
    result = '\n'.join(lines) + '\n'
    if tomllib.loads(result) != data: raise ValueError('TOML metadata roundtrip failed')
    return result


def prepare_python(source, info, all_names, supported):
    metadata_path = source / 'pyproject.toml'
    metadata = tomllib.loads(metadata_path.read_text(encoding='utf-8'))
    backend = metadata['build-system']['build-backend']
    # Current suite projects use Hatchling; refuse silent partial versioning
    # if a repository later switches to an unsupported backend.
    if backend != 'hatchling.build' and not metadata.get('tool', {}).get('hatch'):
        raise ValueError(f'{source}: version adapter requires Hatchling metadata')
    project = metadata['project']
    if 'version' in project.get('dynamic', []):
        raise ValueError(f'{source}: dynamic project version needs an explicit adapter')
    normalize = lambda name: re.sub(r'[-_.]+', '-', name).lower()
    project['version'] = info['python_version']
    # Preserve the component's declared Python compatibility.
    def requirement(text):
        match = re.match(r'\s*([A-Za-z0-9_.-]+)(\[[^]]+\])?', text)
        if not match or normalize(match[1]) not in all_names: return text
        if '@' in text.split(';', 1)[0]: raise ValueError('Internal direct URLs cannot be suite-versioned: ' + text)
        marker = ';' + text.split(';', 1)[1] if ';' in text else ''
        return match[1] + (match[2] or '') + '==' + info['python_version'] + marker
    project['dependencies'] = [requirement(x) for x in project.get('dependencies', [])]
    for group, items in project.get('optional-dependencies', {}).items():
        project['optional-dependencies'][group] = [requirement(x) for x in items]
    metadata['build-system']['requires'] = [requirement(x) for x in metadata['build-system']['requires']]
    scripts = project.get('scripts', {})
    module = '_marketforge_' + info['component']
    code = ['# Generated from the MarketForge manifest; do not edit.', 'import importlib, sys',
            'BUILD_INFO = ' + repr(info),
            'def build_info(): return dict(BUILD_INFO)']
    for index, (name, target) in enumerate(list(scripts.items())):
        if not re.fullmatch(r'[A-Za-z_][\w.]*:[A-Za-z_][\w.]*', target):
            raise ValueError('Unsupported console entry point: ' + target)
        package, function = target.split(':')
        code += [f'def entry_{index}():', '    if sys.argv[1:] == ["--version"]:',
                 '        print(BUILD_INFO["version"]); return 0',
                 f'    function = importlib.import_module({package!r})',
                 f'    for part in {function!r}.split("."): function = getattr(function, part)',
                 '    return function()']
        scripts[name] = module + ':entry_' + str(index)
    folder = source / '.marketforge'; folder.mkdir(exist_ok=True)
    (folder / (module + '.py')).write_text('\n'.join(code) + '\n', encoding='utf-8')
    targets = metadata.setdefault('tool', {}).setdefault('hatch', {}).setdefault('build', {}).setdefault('targets', {})
    for kind in ('sdist', 'wheel'):
        force = targets.setdefault(kind, {}).setdefault('force-include', {})
        # Preserve the same relative path in sdists, install module at wheel root.
        force['.marketforge/' + module + '.py'] = ('.marketforge/' if kind == 'sdist' else '') + module + '.py'
        force['.marketforge/build-info.json'] = ('.marketforge/build-info.json' if kind == 'sdist' else 'marketforge_build/' + info['component'] + '.json')
    metadata_path.write_text(toml_document(metadata), encoding='utf-8')
    return hashlib.sha256(metadata_path.read_bytes()).hexdigest()


def prepare(lock, root, scope='all'):
    contract.validate(lock, locked=True)
    root = Path(root).resolve()
    all_names = set()
    for entry in lock['components'].values():
        if entry['kind'] == 'python' and (root / entry['path'] / 'pyproject.toml').is_file():
            all_names.add(re.sub(r'[-_.]+', '-', tomllib.loads((root / entry['path'] / 'pyproject.toml').read_text(encoding='utf-8'))['project']['name']).lower())
    records = []
    for key, entry in lock['components'].items():
        if scope != 'all' and entry['kind'] != scope: continue
        source = (root / entry['path']).resolve()
        if not source.is_relative_to(root): raise ValueError('Checkout escaped Suite workspace')
        actual = subprocess.check_output(['git', '-C', str(source), 'rev-parse', 'HEAD'], text=True).strip()
        if actual != entry['commit']: raise ValueError(key + ': checkout differs from locked commit')
        if key == 'common_py' and 'workspace_layout' in lock:
            contract.workspace.verify_source(lock,(source / contract.workspace.SOURCE).read_bytes())
        marker = source / '.marketforge/prepared.json'
        if marker.exists():
            previous = contract.read(marker)
            if previous['lock_digest'] != contract.digest(lock): raise ValueError('Use fresh checkouts for a different Suite baseline')
            if entry['kind'] == 'python' and previous.get('metadata_hash') != hashlib.sha256((source / 'pyproject.toml').read_bytes()).hexdigest():
                raise ValueError('Prepared Python metadata was modified')
            records.append(previous); continue
        if subprocess.check_output(['git', '-C', str(source), 'status', '--porcelain'], text=True).strip():
            raise ValueError(key + ': source checkout is dirty; prepare a disposable clean checkout')
        version = contract.versions(lock['version'])
        info = {'product': lock['product'], 'version': lock['version'], 'python_version': version['python'],
                'component': key, 'commit': actual, 'suite_commit': lock['suite_commit'], 'lock_digest': contract.digest(lock)}
        contract.write(source / '.marketforge/build-info.json', info)
        record = dict(info)
        if entry['kind'] == 'python':
            if lock['python'].get('profile_source') == 'component':
                actual_metadata = contract.component_metadata((source / 'pyproject.toml').read_bytes(), contract.PYTHON_COMPONENTS[key], lock['python']['supported_versions'])
                if actual_metadata != entry.get('python_metadata'):
                    raise ValueError(key + ': source metadata differs from frozen baseline')
            record['metadata_hash'] = prepare_python(source, info, all_names, lock['python']['supported_versions'])
        contract.write(marker, record); records.append(record)
    contract.write(root / '.marketforge/versions-prepared.json', {'version': lock['version'], 'components': records})
