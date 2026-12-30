"""Execute component-owned tests and binding checks from pinned sources.

The Suite supplies the interpreter, test extras and external runtime. It does
not implement the component's assertions or change production requirements.
"""
import os
from pathlib import Path
import re
import subprocess
import sys
import tarfile
import tempfile


def check_checkout(source, entry, *, clean=False):
    source = Path(source).resolve(strict=True)
    commit = entry['commit']
    if not re.fullmatch(r'[0-9a-f]{40}', commit):
        raise ValueError('Component qualification requires a pinned commit')
    actual = subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=source, text=True).strip()
    if actual != commit:
        raise ValueError('Qualification checkout differs from pinned commit: ' + str(source))
    if clean and subprocess.check_output(['git', 'status', '--porcelain', '--untracked-files=no'],
                                         cwd=source, text=True).strip():
        raise ValueError('Qualification checkout has modified tracked files: ' + str(source))
    return source


def export_source(source, entry, destination):
    """Tests that inspect metadata must see the ORIGINAL component, not the
    Suite-versioned pyproject and generated launcher wrappers used for wheels."""
    source = check_checkout(source, entry)
    destination = Path(destination)
    destination.mkdir()
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        archive = Path(tmp) / 'source.tar'
        subprocess.run(['git', 'archive', '--format=tar', '--output=' + str(archive), entry['commit']],
                       cwd=source, check=True)
        with tarfile.open(archive) as tar:
            tar.extractall(destination, filter='data')
    return destination


def verify_conventions(lock, root, mf, run):
    """Use Common's generator --check; never reimplement the generator here."""
    common = lock['components']['common_py']
    cpp = lock['components']['common_cpp']
    python_source = check_checkout(Path(root) / common['path'], common, clean=True)
    cpp_source = check_checkout(Path(root) / cpp['path'], cpp, clean=True)
    mf.workspace.verify_source(lock, (python_source / mf.workspace.SOURCE).read_bytes())
    metadata = mf.component_metadata((python_source / 'pyproject.toml').read_bytes(),
                                     mf.PYTHON_COMPONENTS['common_py'], lock['python']['supported_versions'])
    if metadata != common.get('python_metadata'):
        raise ValueError('Common metadata differs from frozen baseline')
    run([sys.executable, '-X', 'utf8', '-I', python_source / 'scripts/sync_conventions.py',
         '--check', '--cpp', cpp_source], cwd=python_source)
    return mf.component_tests.conventions_identity(lock)


def run_python_tests(configuration, projects, metadata, install, execute, python, output, log, evidence, node_module):
    """Run source tests in the existing disposable BUILD venv only.

    This is separate from the wheel/installer tests. No test extra or source
    tree is copied into the runtime venv or production wheelhouse.
    """
    contract = configuration['component_tests']
    common = contract['common_py']
    simulator = contract['simulator_cpp']
    output = Path(output).resolve()
    project = next(p for p in projects if p['name'] == common['distribution'])
    if project['source'] != Path(common['source']).resolve():
        raise ValueError('Common test checkout does not match the wheel source')
    wheel, wheel_metadata = metadata[project['name']]
    if 'dev' not in wheel_metadata.get_all('Provides-Extra', []):
        raise ValueError('Common Python must declare its test dependencies in the dev extra')
    # Install only the component-declared test extra, using the same build
    # resolver and constraints as the wheel build. No Suite-pinned pytest.
    install([project['name'] + '[dev] @ ' + wheel.resolve().as_uri()])
    with tempfile.TemporaryDirectory(prefix='component-tests-', dir=output) as temp:
        work = Path(temp)
        common_source = export_source(project['source'], common, work / 'common')
        simulator_source = check_checkout(simulator['source'], simulator, clean=True)
        # The real private-Node test also runs during installer qualification;
        # use the locked binary here rather than an arbitrary runner PATH node.
        platform = 'windows' if os.name == 'nt' else 'linux'
        node_record = node_module.stage(contract['node_runtime'], work, platform)
        node = work / 'runtime/node' / node_record['executable']
        if not node.is_file():
            raise ValueError('Missing private Node test runtime')
        env = {'QT_QPA_PLATFORM': 'offscreen', 'MT5_TEST_NODE': str(node)}
        common_report = output / evidence.PYTHON_REPORTS['common_py']
        simulator_report = output / evidence.PYTHON_REPORTS['simulator_cpp']
        # The component's pytest config, test discovery and source imports are
        # authoritative. Use absolute interpreter paths; no editable install.
        execute([python, '-X', 'utf8', '-X', 'faulthandler', '-I', '-m', 'pytest',
                 '-vv', '-o', 'console_output_style=classic', '--junitxml', common_report],
                cwd=common_source, log=log, extra_environment=env)
        common_receipt = evidence.receipt(common, common_report)
        # The native job has no Common-Python environment. Run its Python
        # benchmark integration contract here against the just-built Common.
        # Keep cwd outside Common's source tree so it imports the built wheel.
        execute([python, '-X', 'utf8', '-X', 'faulthandler', '-I', '-m', 'pytest', '-vv', '-o', 'console_output_style=classic', '--junitxml', simulator_report,
                 simulator_source / 'tests/test_benchmark_market_store_backtest.py'],
                cwd=work, log=log, extra_environment=env)
        return {'common_py': common_receipt, 'simulator_cpp': evidence.receipt(simulator, simulator_report)}
