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
from pathlib import Path, PurePosixPath, PureWindowsPath
import re
import runpy
from types import SimpleNamespace
import shutil
import subprocess
import sys
import tomllib
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
# The same stdlib adapter is shipped with the installed Python bootstrap.
workspace = SimpleNamespace(**runpy.run_path(str(ROOT/'packaging/python/workspace_layout.py')))
component_tests = SimpleNamespace(**runpy.run_path(str(ROOT/'tools/component_test_evidence.py')))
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
DATA_MANAGER_COMPONENT_TEST = 'tests/test_data_manager_gui_sync_contract.py'
DUKASCOPY_COMPONENT_TEST = 'tests/test_dukascopy_private_runtime_integration.py'
DUKASCOPY_COMPONENT_POLICIES = ('component', 'component-v2')
EXACT_NPM_VERSION = re.compile(r'[1-9][0-9]*\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)')


def load_tool(name):
    spec=importlib.util.spec_from_file_location('marketforge_'+name,ROOT/'tools'/f'{name}.py')
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module


def component_dukascopy_version(lock, *, required=False):
    """Resolve the managed downloader requirement from pinned component metadata.

    The Suite owns the Node distribution, not the npm package requirement.
    Old locks without external_runtime_source retain their historical semantics.
    """
    if lock['build'].get('external_runtime_source') != 'component':
        return lock['build'].get('dukascopy_node')
    metadata = lock['components']['common_py'].get('python_metadata')
    if metadata is None:
        if required:
            raise ValueError('Missing pinned Common Python external runtime metadata')
        return None
    def requirement(record, key):
        if not isinstance(record, dict) or not isinstance(record.get('external_runtime', {}), dict):
            raise ValueError('Invalid pinned external runtime metadata: ' + key)
        return record.get('external_runtime', {}).get('dukascopy')

    runtime = requirement(metadata, 'common_py')
    package = runtime.get('package') if isinstance(runtime, dict) else None
    if not isinstance(package, str) or not package.startswith('dukascopy-node@'):
        raise ValueError('Common Python must declare an exact dukascopy-node package version')
    version = package.split('@', 1)[1]
    if not EXACT_NPM_VERSION.fullmatch(version):
        raise ValueError('Common Python must declare an exact dukascopy-node package version')
    for key in PYTHON_COMPONENTS:
        other = requirement(lock['components'][key].get('python_metadata', {}), key)
        if other is not None and (not isinstance(other, dict) or other.get('package') != package):
            raise ValueError('Conflicting Dukascopy runtime requirement: ' + key)
    if not managed_layout(lock) or 'node_runtime' not in lock['build']:
        raise ValueError('Component Dukascopy requirement needs a managed private Node.js runtime')
    return version


def project_component_runtime(lock, *, required=False):
    """Freeze a compatibility projection for existing installers and readers."""
    if lock['build'].get('external_runtime_source') == 'component':
        version = component_dukascopy_version(lock, required=required)
        if version is not None:
            previous = lock['build'].get('dukascopy_node', version)
            if previous != version:
                raise ValueError('Frozen Dukascopy version differs from component metadata')
            lock['build']['dukascopy_node'] = version
    return lock


def dukascopy_record(lock, *, required=False):
    version=lock.get('build',{}).get('dukascopy_node') if managed_layout(lock) else None
    if required and lock.get('build', {}).get('external_runtime_source') == 'component':
        if version != component_dukascopy_version(lock, required=True):
            raise ValueError('Missing or inconsistent frozen Dukascopy requirement')
    if 'dukascopy_lock' not in lock:
        if version and required:raise ValueError('Missing frozen Dukascopy lock; freeze a new release baseline')
        return None
    if not version:raise ValueError('Frozen Dukascopy lock requires enabled private downloader')
    return load_tool('dukascopy_runtime').validate_record(lock['dukascopy_lock'],version)


def freeze_dukascopy(lock, *, resolver=None, reuse=None):
    """Preserve any validated baseline; otherwise resolve exactly once."""
    project_component_runtime(lock, required=True)
    version=lock['build'].get('dukascopy_node') if managed_layout(lock) else None
    if not version:return lock
    if dukascopy_record(lock):return lock
    if 'promotion' in lock:raise ValueError('Stable promotion must preserve the frozen RC Dukascopy lock')
    if reuse is not None:
        record=reuse(lock)
        if record is not None:
            lock['dukascopy_lock']=record
            dukascopy_record(lock,required=True)
            return lock
    if resolver is None:
        resolver=load_tool('dukascopy_runtime').resolve_lock
    lock['dukascopy_lock']=resolver(version,lock['build']['node_runtime'],load_tool('node_runtime'))
    dukascopy_record(lock,required=True)
    return lock


def earlier_dukascopy_record(lock,repository,release_id):
    """Reuse only an explicitly selected earlier RC's verified frozen graph."""
    import tempfile
    transport=load_tool('artifact_store')
    api=transport.GitHubTransport()
    old=api.request(f'repos/{repository}/releases/{release_id}')
    prior=versions(old['tag_name']);current=versions(lock['version'])
    if (not prior['prerelease'] or not current['prerelease'] or prior['numeric']!=current['numeric']
            or int(old['tag_name'].rsplit('-rc',1)[1])>=int(lock['version'].rsplit('-rc',1)[1])):
        raise ValueError('Dukascopy reuse requires an earlier RC of the same version')
    store=transport.ReleaseArtifactStore(repository,int(release_id),old['tag_name'],old['target_commitish'],api)
    row=store.assets().get('marketforge-suite-lock.json')
    if row is None:return None
    with tempfile.TemporaryDirectory() as tmp:
        path=Path(tmp)/'lock.json'
        store.get('marketforge-suite-lock.json',path,row['digest'])
        previous=validate(read(path),locked=True)
    if store.assets().get('marketforge-suite-lock.json')!=row:
        raise ValueError('Earlier RC lock asset changed during reuse')
    if (previous['version'],previous['suite_commit'])!=(store.version,store.commit):
        raise ValueError('Earlier RC lock identity mismatch')
    if any(previous['build'].get(key)!=lock['build'].get(key) for key in ('dukascopy_node','node_runtime')):
        return None
    return dukascopy_record(previous)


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
# Historical compatibility alias for old test/recipe callers.
USER_DIRECTORIES = workspace.directories(None)


def managed_layout(lock):
    return lock.get("runtime_layout") == MANAGED_LAYOUT


def linux_payload_root(lock):
    # Keep Qt's qt.conf, relative RUNPATHs and all private dependency closures
    # together. /usr/bin exports the public executable names via symlinks.
    return Path("/usr/lib/marketforge" if managed_layout(lock) else "/opt/marketforge")


def verify_managed_paths(root, user, output, family="lightgbm", *, lock=None):
    paths = dict(line.split("=", 1) for line in output.splitlines() if "=" in line)
    wanted = {"root": user, **{key: workspace.path(lock, user, key) for key in
              ("config", "experts", "indicators", "libraries", "output", "logs")},
              "market_data":workspace.path(lock, user, "market_store"),
              "bundled_experts":root/"bin/eas", "bundled_indicators":root/"bin/indicators",
              "bundled_inference":workspace.inference(lock, root, family)}
    if paths.get("inference_backend") != family:
        raise ValueError("Incorrect managed inference selection")
    for key, path in wanted.items():
        if not paths.get(key) or Path(paths[key]).resolve() != path.resolve():
            raise ValueError(f"Incorrect managed runtime path: {key}; expected {path!s}, got {paths.get(key)!r}")
        # Bundled module paths are legacy lookup locations, not required directories.
        if key not in ("bundled_experts", "bundled_indicators") and not path.is_dir():
            raise ValueError("Missing runtime directory: " + str(path))
    for directory in workspace.directories(lock):
        if not (user/directory).is_dir():
            raise ValueError("Missing managed user directory: " + directory)
    for backend in INFERENCE_FAMILIES:
        if not (workspace.inference(lock, user, backend)).is_dir():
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
    return {family: workspace.inference(lock, root, family) / name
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


def private_runtime_identity(node,downloader):
    """Bind installed runtime metadata to the exact installer report."""
    return {'node_metadata_digest':digest(node),'downloader_metadata_digest':digest(downloader),
            'node_version':node['version'],'package':downloader['package'],'dukascopy_cli_entry':downloader['entry'],
            'package_lock_sha256':downloader['package_lock_sha256'],
            'license_inventory_sha256':downloader['license_inventory_sha256'],
            'file_inventory_sha256':downloader['file_inventory_sha256']}


def verify_private_runtime_probe(report,identity,platform):
    expected={'version':'v'+identity['node_version'],'platform':'win32' if platform=='windows' else 'linux','arch':'x64'}
    if (report.get('identity')!=identity or report.get('node_probe')!=expected
            or report.get('cli_help') is not True or report.get('isolated_path') is not True):
        raise ValueError('Incomplete installed private runtime qualification: '+platform)


def dukascopy_component_test_identity(lock):
    entry=lock['components']['common_py']
    return {'repository':entry['repository'],'commit':entry['commit'],
            'path':DUKASCOPY_COMPONENT_TEST}


def verify_dukascopy_integration(report,lock):
    expected={'package':lock['dukascopy_lock']['package'],
              'common_version':versions(lock['version'])['python'],
              'marker_resolution':True}
    if not isinstance(report,dict) or report != expected or report.get('marker_resolution') is not True:
        raise ValueError('Incomplete installed Common/Dukascopy integration')


def verify_dukascopy_common(report,lock):
    if lock['build'].get('dukascopy_qualification_source')=='component-v2':
        if not isinstance(report,dict) or set(report)!={'integration','component_test'}:
            raise ValueError('Incomplete installed Common/Dukascopy evidence')
        verify_dukascopy_integration(report['integration'],lock)
        receipt=report['component_test']
        expected={'source':dukascopy_component_test_identity(lock),
                  'package':lock['dukascopy_lock']['package'],'passed':True}
        if (not isinstance(receipt,dict) or receipt!=expected or receipt.get('passed') is not True):
            raise ValueError('Incomplete installed Common/Dukascopy component test evidence')
        return
    # Frozen historical locks retain their original evidence contract.
    if (report.get('package')!=lock['dukascopy_lock']['package']
            or report.get('common_version')!=versions(lock['version'])['python']
            or report.get('provider')!='offline-js-fixture' or report.get('parquet_ticks')!=2
            or any(report.get(key) is not True for key in ('marker_resolution','foreign_configuration_rejected',
                'missing_node_rejected','missing_cli_rejected','isolated_child','coverage_complete','repeat_skipped','child_failure_rejected'))):
        raise ValueError('Incomplete installed Common/Dukascopy qualification')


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
    frozen=dukascopy_record(lock)
    if frozen:
        runtime=report.get('dukascopy_runtime',{})
        node=report.get('node_runtime',{})
        if (runtime.get('package')!=frozen['package'] or runtime.get('package_lock_source')!='suite-lock'
                or runtime.get('package_lock_sha256')!=frozen['package_lock_sha256']
                or node.get('version')!=lock['build']['node_runtime']['version']
                or node.get('platform')!=platform
                or node.get('archive_sha256')!=lock['build']['node_runtime']['sha256'][platform]
                or not re.fullmatch(r'[a-f0-9]{64}',node.get('files',{}).get('LICENSE',''))):
            raise ValueError('Installer private runtime identity mismatch')
        for filename,field in (('dukascopy-package-lock.json','package_lock_sha256'),
                               ('dukascopy-licenses.json','license_inventory_sha256'),
                               ('dukascopy-SHA256SUMS.json','file_inventory_sha256')):
            matches=list(folder.rglob(filename))
            if len(matches)!=1 or file_sha256(matches[0])!=runtime.get(field):
                raise ValueError('Installer private runtime evidence mismatch: '+filename)
        if read(next(folder.rglob('dukascopy-package-lock.json')))!=frozen['package_lock']:
            raise ValueError('Installer npm lock differs from release baseline')
        licenses=read(next(folder.rglob('dukascopy-licenses.json')))['packages']
        inventory=read(next(folder.rglob('dukascopy-SHA256SUMS.json')))
        if (set(licenses)!=set(frozen['package_lock']['packages'])-{''}
                or inventory.get('package-lock.json')!=frozen['package_lock_sha256']
                or inventory.get('licenses.json')!=runtime['license_inventory_sha256']
                or runtime.get('entry') not in inventory):
            raise ValueError('Installer private runtime inventory incomplete')
        for key,entry in licenses.items():
            pinned=frozen['package_lock']['packages'][key]
            if entry.get('version')!=pinned['version']:
                raise ValueError('Installer npm package version mismatch: '+key)
            if entry.get('installed') is True:
                if key+'/package.json' not in inventory or any(inventory.get(key+'/'+name)!=sha
                        for name,sha in entry['notice_files'].items()):
                    raise ValueError('Installer npm license inventory mismatch: '+key)
            elif not pinned.get('optional') or entry.get('installed') is not False:
                raise ValueError('Installer missing nonoptional npm package: '+key)
    identity={"file": expected, "sha256": checksum, "payload_sha256": payload_checksum}
    if frozen:identity["private_runtime"]=private_runtime_identity(node,runtime)
    return files[0],identity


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


def data_manager_component_test_identity(lock):
    entry=lock['components']['common_py']
    return {'repository':entry['repository'],'commit':entry['commit'],'path':DATA_MANAGER_COMPONENT_TEST}


def verify_data_manager_gui(report, platform, lock=None):
    if lock is not None and lock['build'].get('data_manager_qualification_source') == 'component':
        if not isinstance(report,dict) or set(report) != {'gui','component_test','integration'}:
            raise ValueError('Incomplete installed Data Manager component evidence')
        receipt=report['component_test']
        if (not isinstance(receipt,dict) or receipt != {'source':data_manager_component_test_identity(lock),
                'common_version':versions(lock['version'])['python'],'passed':True}
                or receipt.get('passed') is not True):
            raise ValueError('Incomplete installed Data Manager component evidence')
        gui=report['gui']
        expected='windows' if platform=='windows' else 'xcb'
        if (not isinstance(gui,dict) or gui.get('platform')!=expected or gui.get('window')!='shown'
                or gui.get('icon') is not True or not isinstance(gui.get('style'),str) or not gui['style']):
            raise ValueError('Incomplete installed Data Manager GUI qualification: '+platform)
        if platform=='windows' and gui['style'].lower() not in ('windows11','windowsvista','windows'):
            raise ValueError('Missing Data Manager Windows style')
        integration=report['integration']
        if not isinstance(integration,dict) or set(integration)!={'expected','replay'}:
            raise ValueError('Incomplete Python/C++ MarketStore integration: '+platform)
        expected=integration['expected'];replay=integration['replay']
        if (not isinstance(expected,dict) or set(expected)!={'ticks','bars'}
                or any(type(n) is not int or n<=0 for n in expected.values())
                or not isinstance(replay,dict) or replay!={'status':'completed',**expected}
                or any(type(replay.get(k)) is not int for k in expected)):
            raise ValueError('Incomplete Python/C++ MarketStore integration: '+platform)
        return
    # Historical release evidence retains its original contract.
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


def verify_terminal_report(report,platform,*,installation,user,target,entry_points,private_runtime,developer=False,lock=None):
    """Validate path identities on the runner AND the cross-platform assembler."""
    path_type=PureWindowsPath if platform=='windows' else PurePosixPath
    root=path_type(installation);user=path_type(user);target=path_type(target)
    if not all(path.is_absolute() for path in (root,user,target)):
        raise ValueError('Terminal qualification requires absolute paths')
    suffix='.exe' if platform=='windows' else ''
    scripts=target/('Scripts' if platform=='windows' else 'bin')
    expected={'prefix':target,'virtual_env':target,'cwd':user,'root':user,
              'store':workspace.path(lock,user,'market_store'),'models':workspace.path(lock,user,'models'),'installation':root}
    if (any(not isinstance(report.get(key),str) or path_type(report[key])!=path for key,path in expected.items())
            or any(report.get(key) is not True for key in ('isolated','clean_environment','private_runtime_not_on_path'))
            or report.get('developer') is not developer):
        raise ValueError('Terminal environment qualification mismatch')
    paths=report.get('path_entries',[])
    if (not isinstance(paths,list) or len(paths)<2
            or any(not isinstance(value,str) or not path_type(value).is_absolute() for value in paths)
            or path_type(paths[0])!=scripts or path_type(paths[1])!=root/'bin'
            or any(path_type(value).is_relative_to(root/'runtime') for value in paths)):
        raise ValueError('Terminal PATH qualification mismatch')
    native=('mt5sim-cpp','mt5sim-gui','mt5-inference-cli')
    commands={name:str((root/'bin' if name in native else scripts)/(name+suffix))
              for name in ('python',*entry_points,*native)}
    actual=report.get('commands',{})
    if set(actual)!=set(commands) or any(not isinstance(actual[name],str) or path_type(actual[name])!=path_type(path)
                                        for name,path in commands.items()):
        raise ValueError('Terminal command resolution mismatch')
    if private_runtime:
        expected={'package':private_runtime['package'],'private':True,
                  'node':str(root/'runtime/node'/('node.exe' if platform=='windows' else 'node')),
                  'cli':str(root/'runtime/dukascopy'/private_runtime['dukascopy_cli_entry'])}
        actual=report.get('dukascopy',{})
        if (actual.get('private') is not True or actual.get('package')!=expected['package']
                or any(not isinstance(actual.get(key),str) or path_type(actual[key])!=path_type(expected[key]) for key in ('node','cli'))):
            raise ValueError('Terminal private Dukascopy qualification mismatch')
    if developer:
        if (platform!='windows' or not isinstance(report.get('sdk'),str) or path_type(report['sdk'])!=root/'sdk'
                or report.get('msvc_ready') is not True or report.get('compiler_probe') is not True):
            raise ValueError('Developer Terminal compiler/SDK qualification mismatch')
    elif report.get('sdk') is not None:
        raise ValueError('Ordinary Terminal inherited a developer SDK')


def verify_terminal_phases(lock,evidence,platform,private_runtime,expected_phases):
    env=evidence.get('environment',{})
    installation=env.get('identity',{}).get('installation_root')
    entries=env.get('entry_points',[])
    if not installation or not {'mt5-download-dukascopy-ticks','mt5-update-dukascopy-ticks','mt5-convert'}.issubset(entries):
        raise ValueError('Missing terminal installation/entry-point qualification')
    terminal=evidence.get('terminal_phases',{})
    developer=evidence.get('developer_terminal_phases',{})
    if (evidence.get('checks',{}).get('terminal') is not True or set(terminal)!=expected_phases
            or set(developer)!=(expected_phases if platform=='windows' else set())):
        raise ValueError('Missing terminal qualification phases')
    path_type=PureWindowsPath if platform=='windows' else PurePosixPath
    for phase,report in terminal.items():
        user=path_type(report['root']);target=path_type(report['prefix'])
        wanted=workspace.venv_directory(lock,user)
        if not target.is_relative_to(wanted) or target==wanted:
            raise ValueError('Terminal venv outside managed user installation')
        if phase==('upgrade' if 'upgrade' in expected_phases else 'fresh') and target!=path_type(env['path']):
            raise ValueError('Terminal venv differs from qualified Python environment')
        verify_terminal_report(report,platform,installation=installation,user=user,target=target,
                               entry_points=entries,private_runtime=private_runtime,lock=lock)
        if platform=='windows':
            verify_terminal_report(developer[phase],platform,installation=installation,user=user,target=target,
                                   entry_points=entries,private_runtime=private_runtime,developer=True,lock=lock)


def verify_cli_phases(lock,evidence,platform,expected_phases):
    env=evidence.get('environment',{})
    root=env.get('identity',{}).get('installation_root')
    entries=set(env.get('entry_points',[]))
    reports=evidence.get('cli_phases',{})
    if (not root or not entries or evidence.get('checks',{}).get('cli') is not True
            or set(reports)!=expected_phases):
        raise ValueError('Missing installed CLI qualification phases')
    path_type=PureWindowsPath if platform=='windows' else PurePosixPath
    suffix='.exe' if platform=='windows' else ''
    for report in reports.values():
        if (any(report.get(key) is not True for key in ('isolated_invocation','missing_pointer_rejected','foreign_pointer_rejected'))
                or (platform=='windows' and report.get('windows_cmd_compatible') is not True)
                or set(report.get('commands',{}))!=entries):
            raise ValueError('Incomplete installed CLI qualification')
        for name,row in report['commands'].items():
            if (row.get('version')!=lock['version'] or row.get('help') is not True
                    or not isinstance(row.get('launcher'),str)
                    or path_type(row['launcher'])!=path_type(root)/'bin'/(name+suffix)):
                raise ValueError('Installed CLI entry-point qualification mismatch: '+name)


def verify_windows_doctor_phases(lock,evidence,expected_phases):
    reports=evidence.get('windows_doctor_phases',{})
    if set(reports)!=expected_phases|{'custom_data_root'}:
        raise ValueError('Missing Windows Python doctor qualification phases')
    env=evidence.get('environment',{})
    installation=PureWindowsPath(env['identity']['installation_root'])
    for phase,report in reports.items():
        user=PureWindowsPath(report.get('data_root',''))
        pointer=PureWindowsPath(report.get('environment_pointer',''))
        ready=phase!='custom_data_root'
        if (not user.is_absolute() or pointer!=workspace.environment_pointer(lock,user)
                or PureWindowsPath(report.get('installation_root',''))!=installation
                or report.get('version')!=lock['version'] or report.get('configured') is not ready
                or report.get('status')!=('configured' if ready else 'not_configured')):
            raise ValueError('Wrong Windows Python doctor qualification: '+phase)
        if ready:
            target=PureWindowsPath(report.get('environment') or '')
            if (target==workspace.venv_directory(lock,user) or not target.is_relative_to(workspace.venv_directory(lock,user))
                    or target!=PureWindowsPath(evidence['terminal_phases'][phase]['prefix'])):
                raise ValueError('Wrong Windows Python doctor environment: '+phase)
        elif (report.get('environment') is not None or report.get('missing_setup_rejected') is not True
              or user==PureWindowsPath(reports['fresh']['data_root'])):
            raise ValueError('Missing Windows native-only Python launch qualification')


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
    if platform == "windows":
        custom_gui = evidence.get("custom_data_root_gui", {})
        if (custom_gui.get("platform") != "windows" or custom_gui.get("window") != "shown"
                or custom_gui.get("style", "").lower() not in ("windowsvista", "windows11")):
            raise ValueError("Missing native Simulator GUI probe for registered custom data root")

    if dukascopy_record(lock):
        probes=evidence.get('private_runtime_phases',{})
        common=evidence.get('dukascopy_common_phases',{})
        common_wanted={'fresh','upgrade'} if previous else {'fresh'}
        if (checks.get('private_runtime') is not True or checks.get('dukascopy_common') is not True
                or set(probes)!=wanted or set(common)!=common_wanted):
            raise ValueError('Missing installed Dukascopy qualification phases: '+platform)
        for probe in probes.values():verify_private_runtime_probe(probe,identity['private_runtime'],platform)
        for report in common.values():verify_dukascopy_common(report,lock)
        verify_terminal_phases(lock,evidence,platform,identity['private_runtime'],common_wanted)
        verify_cli_phases(lock,evidence,platform,common_wanted)
        if platform=='windows':verify_windows_doctor_phases(lock,evidence,common_wanted)

    verify_data_manager_phases(lock,evidence,platform)


def verify_data_manager_phases(lock,evidence,platform):
    """Current releases require the installed component test in every Python phase."""
    checks=evidence.get('checks',{})
    exported='mt5-data-manager' in evidence.get('environment',{}).get('entry_points',[])
    if lock['build'].get('data_manager_qualification_source')=='component':
        phases=evidence.get('data_manager_gui_phases',{})
        wanted={'fresh','upgrade'} if lock.get('verification',{}).get('upgrade_from') else {'fresh'}
        if (not exported or checks.get('data_manager_gui') is not True
                or not isinstance(phases,dict) or set(phases)!=wanted):
            raise ValueError('Missing installed Data Manager GUI qualification phases: '+platform)
        for report in phases.values():verify_data_manager_gui(report,platform,lock)
    elif exported:
        if checks.get('data_manager_gui') is not True:
            raise ValueError('Missing installed Data Manager GUI qualification: '+platform)
        verify_data_manager_gui(evidence.get('data_manager_gui',{}),platform,lock)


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
        if entry.get('repository', '').rsplit('/', 1)[-1].lower() in {'mt5-models', 'mt5-orchestrations', 'mt5-research-queries'}:
            raise ValueError('Private content repository cannot be a runtime component: ' + key)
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
    dsl = value.get('dsl_sources', {})
    if historical_receipt and historical and 'dsl_sources' not in value:
        dsl = {}
    elif not isinstance(dsl, dict) or set(dsl) not in (set(), {'models', 'orchestrations'}):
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
    test_policy = component_tests
    if build.get(test_policy.POLICY_KEY) not in (None, test_policy.POLICY):
        raise ValueError('Unknown component test policy')
    if build.get('workspace_source') not in (None, 'component'):
        raise ValueError('Unknown workspace source')
    if 'workspace_layout' in value:
        if build.get('workspace_source') != 'component' or not (locked or 'promotion' in value):
            raise ValueError('Workspace layout must be frozen from Common, not defined by the Suite manifest')
        workspace.validate_record(value['workspace_layout'], value['components']['common_py'])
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
    if 'node_runtime' in build:
        node=build['node_runtime']
        if (not isinstance(node,dict) or set(node)!={'version','sha256'}
                or not isinstance(node['version'],str)
                or not re.fullmatch(r'[1-9][0-9]*\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)',node['version'])
                or not isinstance(node['sha256'],dict) or set(node['sha256'])!={'linux','windows'}
                or any(not isinstance(sha,str) or not re.fullmatch(r'[a-f0-9]{64}',sha)
                       for sha in node['sha256'].values())):
            raise ValueError('build.node_runtime must pin a Node.js version and both x64 archive SHA-256 values')
    if build.get('data_manager_qualification_source') not in (None, 'component'):
        raise ValueError('Unknown Data Manager qualification source')
    if build.get('dukascopy_qualification_source') not in (None, *DUKASCOPY_COMPONENT_POLICIES):
        raise ValueError('Unknown Dukascopy qualification source')
    if (build.get('dukascopy_qualification_source') in DUKASCOPY_COMPONENT_POLICIES
            and build.get('external_runtime_source') != 'component'):
        raise ValueError('Component qualification requires component runtime metadata')
    if build.get('external_runtime_source') not in (None, 'component'):
        raise ValueError('Unknown external runtime source')
    if build.get('external_runtime_source') == 'component':
        if value['python'].get('profile_source') != 'component':
            raise ValueError('Component runtime source requires component Python metadata')
        if not managed_layout(value) or 'node_runtime' not in build:
            raise ValueError('Component runtime source requires managed Node.js runtime')
        if 'dukascopy_node' in build and not (locked or 'promotion' in value):
            raise ValueError('Suite manifest cannot pin component-owned build.dukascopy_node')
        version = component_dukascopy_version(value)
        if version is not None and build.get('dukascopy_node') != version:
            raise ValueError('Frozen Dukascopy version differs from component metadata')
        if version is None and 'dukascopy_node' in build:
            raise ValueError('Frozen Dukascopy version requires pinned component metadata')
    if 'dukascopy_node' in build:
        version=build['dukascopy_node']
        if ('node_runtime' not in build or not isinstance(version,str)
                or not EXACT_NPM_VERSION.fullmatch(version)):
            raise ValueError('build.dukascopy_node requires a private Node.js runtime and an exact version')
    dukascopy_record(value)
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


def fetch_workspace_contract(repository, commit):
    result = gh_json([f'repos/{repository}/contents/{workspace.SOURCE}?ref={commit}'])
    if result.get('type') != 'file' or result.get('path') != workspace.SOURCE or result.get('encoding') != 'base64':
        raise ValueError('Invalid pinned Common workspace source')
    raw = base64.b64decode(result['content'].replace('\n', ''), validate=True)
    if result.get('sha') != hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest():
        raise ValueError('Pinned Common workspace blob checksum mismatch')
    return raw


def freeze_workspace(lock, loader):
    if lock['build'].get('workspace_source') == 'component':
        component = lock['components']['common_py']
        record = workspace.freeze_record(loader(component['repository'], component['commit']),
                                         component['repository'], component['commit'])
        if 'workspace_layout' in lock and lock['workspace_layout'] != record:
            raise ValueError('Pinned Common workspace source differs from lock')
        lock['workspace_layout'] = record
    return lock


def freeze(value, suite_commit, resolver, metadata_loader=None, workspace_loader=None):
    if value.get("dsl_sources"):
        raise ValueError("Private DSL sources are excluded from public distribution")
    lock = copy.deepcopy(validate(value))
    if not SHA.fullmatch(suite_commit):
        raise ValueError('Suite commit must be a full SHA')
    lock['suite_commit'] = suite_commit
    for entry in [*lock['components'].values(), *lock.get('dsl_sources', {}).values()]:
        commit = entry.get('commit') or resolver(entry['repository'], entry['ref'])
        if not SHA.fullmatch(commit):
            raise ValueError('Resolver did not return a full SHA')
        entry['commit'] = commit
        entry.pop('ref', None)
    if metadata_loader is not None:
        discover_python_metadata(lock, metadata_loader)
    # The controller supplies a loader; pure source-ref planning and historical
    # fixtures may omit metadata. Packaging/publication requires the frozen pin.
    project_component_runtime(lock, required=metadata_loader is not None)
    if workspace_loader is not None:
        freeze_workspace(lock, workspace_loader)
    return validate(lock, locked=True)


def outputs(lock):
    result = {'version': lock['version'], 'retention': str(lock['build']['artifact_retention_days']),
              'suite_commit': lock['suite_commit'], 'tool_python': lock['build']['tool_python'], 'lock_digest': digest(lock), 'qt_version': lock['build']['qt']['version']}
    result.update({k:lock['build'][k] for k in ('linux_runner','windows_runner')})
    systems = [lock['build']['linux_runner'], lock['build']['windows_runner']]
    result['python_matrix'] = json.dumps({'os': systems, 'python': lock['python']['supported_versions'], 'profile': lock['python']['profiles']})
    result['cpp_matrix'] = json.dumps({'os': systems})
    result['package_matrix'] = json.dumps({'include':[{'os':systems[0],'platform':'linux'},{'os':systems[1],'platform':'windows'}]})
    for key, entry in lock.get('dsl_sources', {}).items():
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
    if component_tests.enabled(lock):
        py['component_tests'] = {
            key: {**{field: lock['components'][key][field] for field in ('repository', 'commit')},
                  'source': str((ROOT / lock['components'][key]['path']).resolve())}
            for key in ('common_py', 'simulator_cpp')}
        py['component_tests']['common_py']['distribution'] = PYTHON_COMPONENTS['common_py']
        py['component_tests']['node_runtime'] = lock['build']['node_runtime']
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
    if lock.get('dsl_sources'):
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
    component_evidence = {}
    test_contract = component_tests
    for name in expected:
        folder = artifacts / name
        summaries = list(folder.rglob('summary.json'))
        if len(summaries) != 1 or not read(summaries[0]).get('success'):
            raise ValueError('Missing/failed build cell: ' + name)
        cell_summary = read(summaries[0])
        qualified = test_contract.verify_cell(lock, name, cell_summary, summaries[0].parent)
        if qualified is not None:
            component_evidence[name] = qualified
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
    if test_contract.enabled(lock):
        test_contract.verify_compact(lock, component_evidence, expected)
        write(destination / 'component-tests.json', component_evidence)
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
    dukascopy_record(lock,required=True)
    workspace.layout(lock,required=True)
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
        value = freeze(read(args.manifest), sha, lambda repo, ref: gh_json([f'repos/{repo}/commits/{quote(ref, safe="")}'])['sha'], fetch_component_metadata, fetch_workspace_contract)
        workspace.layout(value, required=True)
        if os.environ.get('GITHUB_REPOSITORY'):
            previous = existing_candidate(value['version'], os.environ['GITHUB_REPOSITORY'])
            if previous:
                if {k:v for k,v in previous.items() if k not in {'python_dependencies', 'native_backend_provenance', 'dukascopy_lock'}} != {k:v for k,v in value.items() if k not in {'python_dependencies', 'native_backend_provenance', 'dukascopy_lock'}}:
                    raise ValueError('RC version already identifies another baseline; change version in suite.json')
                if 'dukascopy_lock' in value and value['dukascopy_lock']!=previous.get('dukascopy_lock'):
                    raise ValueError('RC version already identifies another npm baseline')
                value = validate(previous, locked=True)
                dukascopy_record(value,required=True)
        reuse_id=os.environ.get('MF_REUSE_RELEASE_ID')
        if reuse_id and not value.get('dukascopy_lock'):
            # Release storage uses Suite credentials, not private-component credentials.
            original=os.environ.get('GH_TOKEN')
            try:
                if os.environ.get('MF_SUITE_TOKEN'):os.environ['GH_TOKEN']=os.environ['MF_SUITE_TOKEN']
                freeze_dukascopy(value,reuse=lambda lock:earlier_dukascopy_record(lock,os.environ['GITHUB_REPOSITORY'],int(reuse_id)))
            finally:
                if original is None:os.environ.pop('GH_TOKEN',None)
                else:os.environ['GH_TOKEN']=original
        else:freeze_dukascopy(value)
        write(args.lock, value)
    value = validate(read(args.lock), locked=True)
    dukascopy_record(value,required=True)
    workspace.layout(value, required=True)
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
