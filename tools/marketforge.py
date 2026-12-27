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
import tomllib
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
PYTHON_COMPONENTS = {
    'common_py': 'mt5-trading-common',
    'models_py': 'mt5-trading-models',
    'pipeline_py': 'mt5-trading-pipeline',
    'research_py': 'mt5-trading-research',
    'orchestrator_py': 'mt5-trading-orchestrator',
}
CPP_COMPONENTS = ('common', 'inference', 'simulator', 'ea', 'indicator')
LEGACY_COMPONENTS = set(PYTHON_COMPONENTS) | {k + '_cpp' for k in CPP_COMPONENTS[:-1]}
COMPONENTS = LEGACY_COMPONENTS | {'indicator_cpp'}
SHA = re.compile(r'[0-9a-f]{40}')
REPO = re.compile(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+')
VERSION = re.compile(r'v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(?:-rc([1-9][0-9]*))?')


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write(path, value):
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + '\n', encoding='utf-8')


def console_print(message):
    """Log diagnostics even when redirected Windows stdout uses a legacy code page."""
    encoding = getattr(sys.stdout, 'encoding', None)
    if encoding:
        message = message.encode(encoding, errors='backslashreplace').decode(encoding)
    print(message, flush=True)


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


MANAGED_LAYOUT = "marketforge-v1"
RUNTIME_MARKER = "marketforge-runtime-v1"
USER_DIRECTORIES = ("Experts", "Indicators", "Libraries", "MarketData", "Models", "Files",
                    "Output", "Reports", "Logs", "History", "Config", "Runtime")


def managed_layout(lock):
    return lock.get("runtime_layout") == MANAGED_LAYOUT


def linux_payload_root(lock):
    # Keep Qt's qt.conf, relative RUNPATHs and all private dependency closures
    # together. /usr/bin exports the public executable names via symlinks.
    return Path("/usr/lib/marketforge" if managed_layout(lock) else "/opt/marketforge")


def verify_managed_paths(root, user, output, family="lightgbm"):
    paths = dict(line.split("=", 1) for line in output.splitlines() if "=" in line)
    wanted = {"root": user, "config": user/"Config", "experts": user/"Experts",
              "indicators":user/"Indicators", "libraries":user/"Libraries",
              "market_data":user/"MarketData", "output":user/"Output", "logs":user/"Logs",
              "bundled_experts":root/"bin/eas", "bundled_indicators":root/"bin/indicators",
              "bundled_inference":root/"Libraries/Inference"/family}
    if paths.get("inference_backend") != family:
        raise ValueError("Incorrect managed inference selection")
    for key, path in wanted.items():
        if not paths.get(key) or Path(paths[key]).resolve() != path.resolve():
            raise ValueError(f"Incorrect managed runtime path: {key}; expected {path!s}, got {paths.get(key)!r}")
        # Bundled module paths are legacy lookup locations, not required directories.
        if key not in ("bundled_experts", "bundled_indicators") and not path.is_dir():
            raise ValueError("Missing runtime directory: " + str(path))
    for directory in USER_DIRECTORIES:
        if not (user/directory).is_dir():
            raise ValueError("Missing managed user directory: " + directory)
    for backend in INFERENCE_FAMILIES:
        if not (user/"Libraries/Inference"/backend).is_dir():
            raise ValueError("Missing user inference directory: " + backend)
    return paths


INFERENCE_FAMILIES = ("lightgbm", "xgboost", "catboost", "pytorch")


def file_sha256(path):
    with Path(path).open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def inference_paths(root, lock, windows):
    name = "mt5_inference.dll" if windows else "libmt5_inference.so"
    if "inference_backends" not in lock:
        return {"lightgbm": root / ("bin" if windows else "lib") / name}
    return {family: root / "Libraries/Inference" / family / name
            for family in INFERENCE_FAMILIES}


def inference_environment(base, path, windows):
    env = base.copy()
    if windows:
        env["PATH"] = str(path.parent) + ";" + env.get("PATH", "")
    return env


def verify_inference_info(info, family):
    matches = re.findall(r"^Model family\s*:\s*(\w+)\s*$", info, re.MULTILINE)
    if matches != [family.upper()]:
        raise ValueError(f"Expected {family} inference, got: {info}")


def native_archive_specs(lock, platform):
    variant = "all-backends" if "inference_backends" in lock else "lightgbm"
    specs = [("runtime", variant), ("sdk", variant)]
    if platform == "windows":
        specs.extend(("mt5", family) for family in
                     (INFERENCE_FAMILIES if "inference_backends" in lock else ("lightgbm",)))
    return specs


def installer_name(version, platform):
    if platform == "windows":
        return f"marketforge-{version}-windows-x64-setup.exe"
    if platform == "linux":
        return f"marketforge-suite_{version[1:].replace('-rc', '~rc')}_amd64.deb"
    raise ValueError("Unsupported installer platform: " + platform)


def verify_installer_artifact(lock, folder, platform):
    """Bind the exact installable bytes to their packaging and qualification."""
    expected = installer_name(lock["version"], platform)
    files = list(folder.rglob(expected))
    reports = list(folder.rglob("summary.json"))
    if len(files) != 1 or len(reports) != 1:
        raise ValueError("Missing/ambiguous installer or packaging report: " + expected)
    report = read(reports[0])
    checksum = file_sha256(files[0])
    if (report.get("success") is not True or report.get("version") != lock["version"]
            or report.get("lock_digest") != digest(lock) or report.get("installer") != expected
            or report.get("sha256") != checksum):
        raise ValueError("Installer packaging identity/checksum mismatch: " + expected)
    payload_checksum = report.get("payload_sha256", "")
    if not re.fullmatch(r"[a-f0-9]{64}", payload_checksum):
        raise ValueError("Missing packaged payload checksum: " + expected)
    return files[0], {"file": expected, "sha256": checksum, "payload_sha256": payload_checksum}


def payload_inventory(root):
    """All regular installed payload files, excluding the inventory itself."""
    return {p.relative_to(root).as_posix(): file_sha256(p)
            for p in sorted(root.rglob("*"))
            if p.is_file() and p != root / "installed-payload.json"}


def verify_installed_payload(root, windows=None):
    manifest = root / "installed-payload.json"
    expected = read(manifest)
    actual = payload_inventory(root)
    # NSIS generates these at installation time, outside the payload archive.
    if windows is None:windows = sys.platform == "win32"
    if windows:
        actual.pop("Uninstall.exe", None)
    if not expected or actual != expected:
        differing = sorted(k for k in actual.keys() | expected.keys()
                           if actual.get(k) != expected.get(k))
        raise ValueError("Installed payload differs: " + ", ".join(differing[:20]))
    return file_sha256(manifest)


def verify_data_manager_gui(report, platform):
    expected='windows' if platform=='windows' else 'xcb'
    if (report.get('platform')!=expected or report.get('window')!='shown'
            or not report.get('style') or report.get('inventory') is not True
            or report.get('icon') is not True
            or report.get('ticks')!=4 or report.get('candles')!=2):
        raise ValueError('Incomplete installed Data Manager GUI qualification: '+platform)
    if platform=='windows' and report.get('style','').lower() not in ('windows11','windowsvista','windows'):
        raise ValueError('Missing Data Manager Windows style')
    if (report.get('decimal_separator') != ',' or
            any(report.get(key) is not True for key in ('json_parquet', 'ohlc', 'metadata_preserved', 'repeat_sync')) or
            report.get('native_replay') != {'status': 'completed', 'ticks': 4, 'bars': 2}):
        raise ValueError('Incomplete Python/C++ MarketStore integration: '+platform)


def verify_installation_evidence(lock, evidence, installer_folder, platform):
    _, identity = verify_installer_artifact(lock, installer_folder, platform)
    checks = evidence.get("checks", {})
    required = ("default_user_root", "development_isolation", "payload_integrity",
                "desktop_gui", "inference_selection", "upgrade_data_preserved")
    if (evidence.get("success") is not True or evidence.get("installer") != identity
            or evidence.get("platform") != ("win32" if platform == "windows" else "linux")
            or any(checks.get(k) is not True for k in required if k != "upgrade_data_preserved"
                   or lock.get("verification", {}).get("upgrade_from"))):
        raise ValueError("Incomplete final installer qualification: " + platform)
    if platform == "windows":
        windows_checks = ("installed_sdk", "example_sources", "windows_shortcuts", "developer_terminal", "developer_compiler", "custom_data_root", "example_selection")
        if lock.get("verification", {}).get("upgrade_from"):
            windows_checks += ("remove_old",)
        if any(checks.get(k) is not True for k in windows_checks):
            raise ValueError("Incomplete final installer qualification: Windows integration")
    phases = evidence.get("payloads", {})
    wanted = {"native_only", "fresh", "reinstall"}
    if platform == "windows":wanted.add("custom_data_root")
    if lock.get("verification", {}).get("upgrade_from"):
        wanted.add("upgrade")
    if set(phases) != wanted or any(v != identity["payload_sha256"] for v in phases.values()):
        raise ValueError("Installer payload qualification mismatch: " + platform)
    previous = lock.get("verification", {}).get("upgrade_from")
    if previous:
        older = evidence.get("previous_installer", {})
        if (older.get("file") != installer_name(previous, platform)
                or not re.fullmatch(r"[a-f0-9]{64}", older.get("sha256", ""))):
            raise ValueError("Missing previous installer identity: " + platform)
    expected_platform = "windows" if platform == "windows" else "xcb"
    gui = evidence.get("desktop_gui", {})
    if gui.get("platform") != expected_platform or gui.get("window") != "shown":
        raise ValueError("Missing desktop platform GUI probe: " + platform)
    if platform == "windows" and gui.get("style", "").lower() not in ("windowsvista", "windows11"):
        raise ValueError("Missing native Windows style: " + platform)

    if 'mt5-data-manager' in evidence.get('environment',{}).get('entry_points',[]):
        if checks.get('data_manager_gui') is not True:
            raise ValueError('Missing installed Data Manager GUI qualification: '+platform)
        verify_data_manager_gui(evidence.get('data_manager_gui',{}),platform)


def verify_sdk_evidence(lock, folder, summary, platform):
    evidence=summary.get("sdk_verification",{})
    if set(evidence)!=set(INFERENCE_FAMILIES) or any(row!={"examples":True,"host_replay":True} for row in evidence.values()):
        raise ValueError("Missing relocated SDK verification: "+platform)
    archives=list(folder.rglob(f"marketforge-{lock['version']}-sdk-{platform}-x64-all-backends.zip"))
    if len(archives)!=1 or summary.get("sdk_archive_sha256")!=file_sha256(archives[0]):
        raise ValueError("Missing/invalid developer SDK archive: "+platform)


def validate_native_provenance(lock, records, windows):
    if set(records) != set(INFERENCE_FAMILIES):
        raise ValueError("Incomplete native backend provenance")
    for family, record in records.items():
        if (record.get("backend") != family or
                record.get("version") != lock["inference_backends"][family] or
                record.get("preset") != ("release-windows" if windows else "release-linux")):
            raise ValueError("Native SDK identity mismatch: " + family)
        if family in ("lightgbm", "xgboost"):
            if not SHA.fullmatch(record.get("commit", "")):
                raise ValueError("Missing native source SHA: " + family)
            if family == "lightgbm" and record["commit"] != lock["dependencies"]["lightgbm"]["commit"]:
                raise ValueError("Wrong pinned LightGBM source")
        else:
            sources = record.get("sources", [])
            if not sources or any(not re.fullmatch(r"[a-f0-9]{64}", row.get("sha256", "")) or
                                  not row.get("url", "").startswith("https://") for row in sources):
                raise ValueError("Missing native vendor source digest: " + family)


def verify_backend_rows(lock, report, windows):
    paths = inference_paths(Path(), lock, windows)
    rows = [row for row in report.get("binaries", []) if row.get("component") == "inference_cpp"]
    if len(rows) != len(paths):
        raise ValueError("Missing or duplicate inference backend evidence")
    by_family = {row.get("backend"): row for row in rows}
    for family, path in paths.items():
        row = by_family.get(family, {})
        if (row.get("file", "").replace("\\", "/") != path.as_posix() or
                row.get("commit") != lock["components"]["inference_cpp"]["commit"] or
                row.get("version") != lock["version"] or row.get("lock_digest") != digest(lock)):
            raise ValueError("Incorrect inference backend evidence: " + family)


def validate(value, locked=False, *, historical_receipt=False):
    if value.get('schema') != 1 or value.get('product') != 'MarketForge Suite':
        raise ValueError('Expected MarketForge Suite manifest schema 1')
    versions(value.get('version', ''))
    keys = set(value.get('components', {}))
    historical = tuple(map(int, versions(value['version'])['numeric'].split('.'))) < (1, 1, 0)
    if keys != COMPONENTS and not (historical and keys == LEGACY_COMPONENTS):
        raise ValueError('Manifest must contain all ten Python/C++ components (nine only before v1.1.0)')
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
    if historical_receipt and historical and 'dsl_sources' not in value:
        dsl = {}
    elif not isinstance(dsl, dict) or set(dsl) != {'models', 'orchestrations'}:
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
    if "runtime_layout" in value and value["runtime_layout"] != MANAGED_LAYOUT:
        raise ValueError("Unknown runtime layout")
    if "inference_backends" in value:
        backends = value["inference_backends"]
        if (not isinstance(backends, dict) or set(backends) != set(INFERENCE_FAMILIES)
                or any(not isinstance(v, str) or not re.fullmatch(r"v?\d+\.\d+\.\d+", v)
                       for v in backends.values())):
            raise ValueError("Declare all four versioned inference backends")
    if "native_backend_provenance" in value:
        evidence = value["native_backend_provenance"]
        if "inference_backends" not in value or set(evidence) != {"linux", "windows"}:
            raise ValueError("Incomplete native backend platform provenance")
        for platform, records in evidence.items():
            validate_native_provenance(value, records, platform == "windows")
    if value['python'].get('profile_source') not in (None, 'component'):
        raise ValueError('Unknown Python profile source')
    if value['python'].get('profile_source') == 'component':
        for key in PYTHON_COMPONENTS:
            if {'extras', 'windows_extras'} & value['components'][key].keys():
                raise ValueError('Component-owned profiles cannot declare Suite extras: ' + key)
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


def component_metadata(raw, name, supported):
    """Validate static PEP 621 metadata from the pinned source commit."""
    try:
        from packaging.specifiers import SpecifierSet
        from packaging.requirements import Requirement
    except ImportError:
        from pip._vendor.packaging.specifiers import SpecifierSet
        from pip._vendor.packaging.requirements import Requirement
    # Git checkout may translate LF to CRLF on Windows.
    raw = raw.replace(b'\r\n', b'\n')
    document = tomllib.loads(raw.decode('utf-8'))
    project = document['project']
    if project.get('name') != name:
        raise ValueError(f'{name}: unexpected distribution name')
    if set(project.get('dynamic', [])) & {'requires-python', 'dependencies', 'optional-dependencies'}:
        raise ValueError(f'{name}: dynamic dependency metadata is unsupported')
    requirement = project.get('requires-python')
    if not requirement:
        raise ValueError(f'{name}: missing requires-python')
    spec = SpecifierSet(requirement)
    unsupported = [v for v in supported if not spec.contains(v + '.0', prereleases=True)]
    if unsupported:
        raise ValueError(f'{name}: {requirement} does not support {unsupported}')
    extras = project.get('optional-dependencies', {})
    if 'full' not in extras:
        raise ValueError(f'{name}: missing component full extra')
    for text in [*project.get('dependencies', []), *(r for group in extras.values() for r in group)]:
        Requirement(text)
    runtimes = document.get('tool', {}).get('marketforge', {}).get('external-runtime', {})
    if not isinstance(runtimes, dict):
        raise ValueError(f'{name}: invalid external runtime metadata')
    for key, runtime in runtimes.items():
        if (not re.fullmatch(r'[a-z0-9-]+', key) or not isinstance(runtime, dict)
                or set(runtime) != {'commands', 'package'}
                or not isinstance(runtime['commands'], list) or not runtime['commands']
                or any(not isinstance(cmd, str) or not re.fullmatch(r'[a-zA-Z0-9_-]+', cmd)
                       for cmd in runtime['commands'])
                or not isinstance(runtime['package'], str) or not runtime['package']):
            raise ValueError(f'{name}: invalid external runtime {key}')
    return {**({'external_runtime': runtimes} if runtimes else {}),
            'sha256': hashlib.sha256(raw).hexdigest(), 'requires_python': requirement,
            'dependencies': project.get('dependencies', []), 'optional_dependencies': extras}


def selected_profile(entry, profile, windows=False, *, component=False):
    if component:
        return ['full'] if profile == 'full' else []
    return sorted(set(entry.get('extras', {}).get(profile, []) +
                      (entry.get('windows_extras', {}).get(profile, []) if windows else [])))


def fetch_component_metadata(repository, commit):
    result = gh_json([f'repos/{repository}/contents/pyproject.toml?ref={commit}'])
    return base64.b64decode(result['content'])


def discover_python_metadata(lock, loader):
    if lock['python'].get('profile_source') != 'component':
        return lock
    for key, name in PYTHON_COMPONENTS.items():
        entry = lock['components'][key]
        record = component_metadata(loader(entry['repository'], entry['commit']), name,
                                    lock['python']['supported_versions'])
        if 'python_metadata' in entry and entry['python_metadata'] != record:
            raise ValueError(f'{name}: pinned metadata differs from lock')
        entry['python_metadata'] = record
    return lock


def freeze(value, suite_commit, resolver, metadata_loader=None):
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
    if metadata_loader is not None:
        discover_python_metadata(lock, metadata_loader)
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
        py['projects'].append({k: v for k, v in entry.items() if k in {'extras', 'windows_extras'}} | {'path': source_path(ROOT / entry['path'], directory), 'component_profiles': lock['python'].get('profile_source') == 'component'})
    write(directory / 'python.json', py)
    write(directory / 'cpp.json', cpp_config(lock))


def cpp_config(value):
    return {'schema': 1, 'sources': {key: {'repository': value['components'][key + '_cpp']['repository'],
            'ref': value['components'][key + '_cpp'].get('commit', value['components'][key + '_cpp'].get('ref')),
            'path': value['components'][key + '_cpp']['path']}
            for key in CPP_COMPONENTS if key + '_cpp' in value['components']},
            'dependencies': {key: entry['commit'] for key, entry in value['dependencies'].items()},
            **({'inference_backends': value['inference_backends']} if 'inference_backends' in value else {}),
            **({'runtime_layout': value['runtime_layout']} if 'runtime_layout' in value else {})}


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


def expected_cells(lock):
    expected = ['marketforge-cpp-' + os_name for os_name in (lock['build']['linux_runner'], lock['build']['windows_runner'])]
    expected += ['marketforge-python-' + os_name + '-' + py + '-' + profile
                 for os_name in (lock['build']['linux_runner'], lock['build']['windows_runner'])
                 for py in lock['python']['supported_versions'] for profile in lock['python']['profiles']]
    expected += ['marketforge-dsl']
    expected += ['marketforge-installers-' + os_name for os_name in (lock['build']['linux_runner'], lock['build']['windows_runner'])]
    expected += ['marketforge-validation-' + os_name for os_name in (lock['build']['linux_runner'], lock['build']['windows_runner'])]
    return expected


def collect(lock, artifacts, destination, *, copy_cells=True):
    """Validate all cells; optionally retain only compact evidence."""
    artifacts, destination = Path(artifacts), Path(destination)
    if destination.exists(): raise ValueError("Use a new Suite output directory")
    expected = expected_cells(lock)
    inventories = {}
    native_provenance = {}
    reuse = {}
    for name in expected:
        folder = artifacts / name
        summaries = list(folder.rglob('summary.json'))
        if len(summaries) != 1 or not read(summaries[0]).get('success'):
            raise ValueError('Missing/failed build cell: ' + name)
        cell_summary = read(summaries[0])
        for field in ('cross_rc_reuse', 'compiler_cache'):
            if field in cell_summary:
                reuse.setdefault(name, {})[field] = cell_summary[field]
        reports = list(folder.rglob('marketforge-versions.json'))
        if len(reports) != 1 or read(reports[0]).get('version') != lock['version'] or read(reports[0]).get('lock_digest') != digest(lock):
            raise ValueError('Wrong version/baseline: ' + name)
        if "inference_backends" in lock and name.startswith("marketforge-cpp-"):
            platform = "windows" if name.endswith(lock["build"]["windows_runner"]) else "linux"
            records = read(summaries[0]).get("native_backend_provenance", {})
            validate_native_provenance(lock, records, platform == "windows")
            verify_backend_rows(lock, read(reports[0]), platform == "windows")
            native_provenance[platform] = records
            if managed_layout(lock):
                verify_sdk_evidence(lock,folder,read(summaries[0]),platform)
        if name.startswith('marketforge-validation-'):
            evidence=read(folder/'installation.json')
            required={'fresh_install','native','python','reinstall','uninstall','data_preserved'}
            if evidence.get('lock_digest')!=digest(lock) or evidence.get('version')!=lock['version'] or any(evidence.get('checks',{}).get(k) is not True for k in required):
                raise ValueError('Incomplete installation verification: '+name)
            if managed_layout(lock) and evidence.get("checks", {}).get("managed_layout") is not True:
                raise ValueError("Missing managed runtime verification: " + name)
            if managed_layout(lock) and any(evidence.get("checks", {}).get(k) is not True for k in ("native_only_gui","terminal")):
                raise ValueError("Missing native GUI or terminal verification: " + name)
            if "inference_backends" in lock and set(evidence.get("inference_backends", [])) != set(INFERENCE_FAMILIES):
                raise ValueError("Missing installed inference backend verification: " + name)
            if managed_layout(lock):
                runner = name.removeprefix("marketforge-validation-")
                platform = "windows" if runner == lock["build"]["windows_runner"] else "linux"
                verify_installation_evidence(lock, evidence, artifacts/("marketforge-installers-"+runner), platform)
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
    if "native_backend_provenance" in lock and native_provenance != lock["native_backend_provenance"]:
        raise ValueError("Stable backend SDK provenance differs from RC")
    destination.mkdir(parents=True)
    if "inference_backends" in lock:
        write(destination / "native-backend-provenance.json", native_provenance)
    if copy_cells:
        for name in expected: shutil.copytree(artifacts / name, destination / name)
    write(destination / 'suite.lock.json', lock)
    write(destination / 'python-dependencies.json', inventories)
    if reuse:
        write(destination / 'build-reuse.json', reuse)
    write(destination / 'summary.json', {'success': True, 'version': lock['version'], 'lock_digest': digest(lock), 'cells': expected})
    write(destination / 'SHA256SUMS.json', {p.relative_to(destination).as_posix(): file_sha256(p)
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


def record_candidate(lock, repository, dependencies, native_provenance=None):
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
    if "inference_backends" in lock:
        if native_provenance is None:
            raise ValueError("Missing native backend provenance")
        lock["native_backend_provenance"] = native_provenance
        validate(lock, locked=True)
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
        value = freeze(read(args.manifest), sha, lambda repo, ref: gh_json([f'repos/{repo}/commits/{quote(ref, safe="")}'])['sha'], fetch_component_metadata)
        if os.environ.get('GITHUB_REPOSITORY'):
            previous = existing_candidate(value['version'], os.environ['GITHUB_REPOSITORY'])
            if previous:
                if {k:v for k,v in previous.items() if k not in {'python_dependencies', 'native_backend_provenance'}} != {k:v for k,v in value.items() if k not in {'python_dependencies', 'native_backend_provenance'}}:
                    raise ValueError('RC version already identifies another baseline; change version in suite.json')
                value = validate(previous, locked=True)
        write(args.lock, value)
    value = validate(read(args.lock), locked=True)
    if value['python'].get('profile_source') == 'component' and any('python_metadata' not in value['components'][key] for key in PYTHON_COMPONENTS):
        raise ValueError('Missing pinned Python metadata; freeze a new baseline')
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
    elif args.command == 'record':
        record_candidate(value, os.environ['GITHUB_REPOSITORY'], read(args.output / 'python-dependencies.json'),
                         read(args.output / 'native-backend-provenance.json') if 'inference_backends' in value else None)


if __name__ == '__main__': main()
