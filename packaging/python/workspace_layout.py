"""Read the frozen Common workspace contract without importing Common.

This stdlib-only adapter is shared by Suite tooling and installed bootstraps.
The legacy registry is solely a compatibility recipe for pre-S5 locks; new
releases must carry the component-owned projection (see marketforge.freeze).
"""
import hashlib
import json
from pathlib import Path
import re

SOURCE = 'src/mt5_trading_common/paths/conventions.json'
POLICY = 'component'
LEGACY_NAMES = dict(zip(
    ('experts', 'indicators', 'libraries', 'market_store', 'models', 'files',
     'output', 'reports', 'logs', 'history', 'config', 'runtime', 'dukascopy',
     'histdata', 'inferences', 'orchestrations', 'benchmark', 'inference'),
    ('Experts', 'Indicators', 'Libraries', 'MarketData', 'Models', 'Files',
     'Output', 'Reports', 'Logs', 'History', 'Config', 'Runtime', 'Dukascopy',
     'HistData', 'Inferences', 'Orchestrations', 'Benchmark', 'Inference')))
LEGACY_LAYOUT = {
    'names': LEGACY_NAMES,
    'directories': list(LEGACY_NAMES)[:-1],
    'environment': {'market_store': 'MT5_STORE', 'models': 'MT5_MODELS_ROOT',
                    'orchestrations': 'MT5_ORCHESTRATIONS_ROOT', 'logs': 'MT5_LOGS_ROOT',
                    'reports': 'MT5_REPORTS_ROOT', 'output': 'MT5_OUTPUT_ROOT',
                    'benchmark': 'MT5_BENCHMARK_ROOT'},
    'root_environment': 'MT5_ROOT',
}
# These are Suite-owned provisioning rules, not another Common root registry.
# Subdirectories are Suite UI/installer defaults, not MarketStore internals.
OUTPUT_DIRECTORIES = {
    'logs': ('Installer', 'Simulator', 'DataManager', 'Download', 'Conversion',
             'Pipeline', 'Research', 'Orchestrator', 'Inference'),
    'reports': ('Backtests', 'MarketData', 'Research', 'Training', 'Orchestrations'),
    'output': ('Backtests', 'Datasets', 'Features', 'Predictions', 'Signals'),
}
FAMILIES = ('lightgbm', 'xgboost', 'catboost', 'pytorch')


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def validate_layout(layout):
    if not isinstance(layout, dict) or set(layout) != {'names', 'directories', 'environment', 'root_environment'}:
        raise ValueError('Invalid workspace contract')
    names, directories, env = (layout[key] for key in ('names', 'directories', 'environment'))
    if (not isinstance(names, dict) or not isinstance(directories, list) or not isinstance(env, dict)
            or not all(isinstance(k, str) and re.fullmatch(r'[a-z][a-z0-9_]*', k) for k in names)
            or not all(isinstance(k, str) for k in directories)
            or len(set(directories)) != len(directories)
            or not {'experts', 'indicators', 'libraries', 'market_store', 'models', 'files', 'output',
                    'reports', 'logs', 'config', 'runtime', 'inferences'} <= set(directories)
            or set(names) != set(directories) | {'inference'}
            or not {'market_store', 'models'} <= set(env) <= set(directories)):
        raise ValueError('Invalid workspace registry')
    # Portable single path components: no shell/NSIS metacharacters, aliases,
    # drive names or Windows device names.
    for value in names.values():
        if (not isinstance(value, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', value)
                or value.endswith('.') or value.split('.')[0].upper() in
                {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)), *(f'LPT{i}' for i in range(1, 10))}):
            raise ValueError('Unsafe workspace name: ' + repr(value))
    if (len({names[k].casefold() for k in directories}) != len(directories)
            or any(names[k].casefold() == 'venvs' for k in directories)):
        raise ValueError('Colliding workspace names')
    variables = [layout['root_environment'], *env.values()]
    if (not all(isinstance(v, str) and re.fullmatch(r'MT5_[A-Z0-9_]+', v) for v in variables)
            or len(set(variables)) != len(variables) or 'MT5_PROJECTS' in variables):
        raise ValueError('Invalid workspace environment registry')
    return layout


def project(raw):
    """Project only workspace fields. MarketStore and dependency internals stay in Common."""
    contract = json.loads(raw)
    directories = contract['workspace_directories']
    if not isinstance(directories, list) or not all(isinstance(k, str) for k in directories):
        raise ValueError('Invalid Common workspace directory registry')
    return validate_layout({
        'names': {key: contract['names'][key] for key in (*directories, 'inference')},
        'directories': directories,
        'environment': contract['workspace_environment'],
        # MT5_ROOT is the existing public root selection interface. Common
        # may explicitly declare it when the root environment contract grows.
        'root_environment': contract.get('workspace_root_environment', 'MT5_ROOT'),
    })


def freeze_record(raw, repository, commit):
    layout = project(raw)
    return {'source': {'repository': repository, 'commit': commit, 'path': SOURCE,
                       'sha256': hashlib.sha256(raw.replace(b'\r\n', b'\n')).hexdigest()},
            'layout': layout, 'layout_sha256': digest(layout)}


def validate_record(record, component=None):
    if not isinstance(record, dict) or set(record) != {'source', 'layout', 'layout_sha256'}:
        raise ValueError('Invalid frozen workspace record')
    source = record['source']
    if (not isinstance(source, dict) or set(source) != {'repository', 'commit', 'path', 'sha256'}
            or source['path'] != SOURCE
            or not isinstance(source['repository'], str) or not re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', source['repository'])
            or not isinstance(source['commit'], str) or not re.fullmatch(r'[0-9a-f]{40}', source['commit'])
            or not isinstance(source['sha256'], str) or not re.fullmatch(r'[0-9a-f]{64}', source['sha256'])
            or (component is not None and (source['repository'], source['commit']) != (component['repository'], component['commit']))):
        raise ValueError('Invalid frozen workspace source identity')
    layout = validate_layout(record['layout'])
    if record['layout_sha256'] != digest(layout):
        raise ValueError('Frozen workspace projection checksum mismatch')
    return layout


def layout(config=None, *, required=False):
    config = config or {}
    record = config.get('workspace_layout')
    if record is not None:
        return validate_record(record, config.get('components', {}).get('common_py'))
    if required and (config.get('build', {}).get('workspace_source') == POLICY or config.get('workspace_source') == POLICY):
        raise ValueError('Missing frozen Common workspace contract; freeze a new release baseline')
    return LEGACY_LAYOUT


def name(config, key):
    return layout(config)['names'][key]


def path(config, root, key):
    # Preserve PureWindowsPath when cross-validating Windows evidence on Linux.
    return root / name(config, key)


def directories(config):
    return tuple(name(config, key) for key in layout(config)['directories'])


def inference(config, root, family=''):
    result = path(config, root, 'libraries') / name(config, 'inference')
    return result / family if family else result


def environment(config, root):
    contract = layout(config)
    return {contract['root_environment']: str(root),
            **{variable: str(path(config, root, key)) for key, variable in contract['environment'].items()}}


def environment_name(config, key):
    return layout(config)['environment'][key]


def root_environment(config):
    return layout(config)['root_environment']


def provisioned_paths(config, root, *, include_inference=True):
    result = [root / directory for directory in directories(config)]
    result.extend(path(config, root, key) / child for key, children in OUTPUT_DIRECTORIES.items() for child in children)
    if include_inference:
        result.extend(inference(config, root, family) for family in FAMILIES)
    return result


# Suite-owned paths. They are intentionally separate from the component registry.
# The key is based on the complete frozen Suite lock, not the workspace hash.
def installation_key(config):
    return config['version'] + '-' + config.get('lock_digest', digest(config))[:16]


def venv_base(config, root):
    return root / ('.venv' if config.get('runtime_layout') == 'marketforge-v1' else 'venvs')


def venv_directory(config, root):
    return venv_base(config, root) / installation_key(config)


def environment_pointer(config, root):
    base = path(config, root, 'config') if config.get('runtime_layout') == 'marketforge-v1' else root
    return base / 'installations' / installation_key(config) / 'python-env.txt'


def environment_marker(target):
    return target / 'marketforge-environment.json'


def data_manager_logs(config, root):
    return path(config, root, 'logs') / 'DataManager'


def python_logs(config, root):
    return path(config, root, 'logs') / 'Python' / installation_key(config)


def python_environment_projection(config):
    root = Path()
    return {'pointer': environment_pointer(config, root).as_posix(),
            'venv_directory': venv_directory(config, root).as_posix(),
            'marker': environment_marker(root).as_posix(),
            'data_manager_logs': data_manager_logs(config, root).as_posix()}


def verify_source(config, raw):
    """Check a checkout or wheel against both parts of the frozen record."""
    layout(config, required=True)
    if 'workspace_layout' not in config:
        return
    record = config['workspace_layout']
    if (hashlib.sha256(raw.replace(b'\r\n', b'\n')).hexdigest() != record['source']['sha256']
            or project(raw) != record['layout']):
        raise ValueError('Common workspace source differs from frozen baseline')
