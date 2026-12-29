"""Inspect the actual relocated binaries; never infer versions from filenames."""
import argparse
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


spec = importlib.util.spec_from_file_location("marketforge", Path(__file__).with_name("marketforge.py"))
mf = importlib.util.module_from_spec(spec); spec.loader.exec_module(mf)


# Do not import hashlib/ssl/site in this child: their system OpenSSL may have
# the same SONAME as a different OpenSSL shipped with the native runtime.
LIBRARY_PROBE = r"""
import ctypes
import os
import sys

handles = [os.add_dll_directory(path) for path in dict.fromkeys([sys.argv[2], os.path.dirname(sys.argv[1])])] if sys.platform == "win32" else []
try:
    library = ctypes.CDLL(sys.argv[1])
    function = library.marketforge_build_info
    function.argtypes = []
    function.restype = ctypes.c_char_p
    value = function()
    if value is None:
        raise RuntimeError("marketforge_build_info returned NULL")
    sys.stdout.buffer.write(value)
finally:
    for handle in handles:
        handle.close()
"""


def probe_library(path, root, *, timeout=30):
    # A separate process for every library also prevents dependencies loaded by
    # an earlier component from changing resolution for subsequent components.
    command = [sys.executable, "-X", "utf8", "-I", "-S", "-c", LIBRARY_PROBE,
               str(path.resolve()), str((root / "bin").resolve())]
    try:
        result = subprocess.run(command, capture_output=True, text=True,
                                encoding="utf-8", timeout=timeout)
    except subprocess.TimeoutExpired as exc:
        raise RuntimeError(f"Native version probe timed out: {path}") from exc
    if result.returncode:
        raise RuntimeError(f"Native version probe failed for {path}:\n{result.stderr.strip()}")
    try:
        info = json.loads(result.stdout)
        if not isinstance(info, dict):
            raise ValueError("expected a JSON object")
        return info
    except ValueError as exc:
        raise ValueError(f"Invalid native version metadata from {path}: {exc}") from exc


def verify(root, lock, example_root=None):
    root = root.resolve()
    rows = []
    for name in ('mt5sim-cpp', 'mt5sim-gui', 'mt5-inference-cli'):
        path = root / 'bin' / (name + ('.exe' if sys.platform == 'win32' else ''))
        result = subprocess.run([str(path), '--version'], check=True, capture_output=True, text=True, encoding='utf-8')
        if result.stdout.strip() != lock['version']: raise ValueError('Incorrect executable Suite version: ' + str(path))
        rows.append({'file': str(path.relative_to(root)), 'version': result.stdout.strip()})
    folder = root / ('bin' if sys.platform == 'win32' else 'lib')
    suffix = '*.dll' if sys.platform == 'win32' else '*.so*'
    files = [(p, 'common_cpp') for p in folder.glob('*mt5_trading_common*') if p.is_file() and (p.suffix == '.dll' or '.so' in p.name)]
    backend_files = {}
    if "inference_backends" in lock:
        for family, path in mf.inference_paths(root, lock, sys.platform == "win32").items():
            if not path.is_file():
                raise ValueError("Missing inference backend: " + family)
            result = subprocess.run([str(root / "bin" / ("mt5-inference-cli.exe" if sys.platform == "win32" else "mt5-inference-cli")),
                                     "--library", str(path), "--info"], check=True, capture_output=True,
                                    text=True, encoding="utf-8", timeout=120,
                                    env=mf.inference_environment(os.environ, path, sys.platform == "win32"))
            mf.verify_inference_info(result.stdout, family)
            backend_files[path] = family
            files.append((path, "inference_cpp"))
    else:
        files += [(p, 'inference_cpp') for p in folder.glob('*mt5_inference*') if p.is_file() and (p.suffix == '.dll' or '.so' in p.name)]
    files += [(p, 'ea_cpp') for p in (mf.workspace.path(lock,example_root,'experts') if example_root else root / 'bin/eas').glob(suffix)]
    required = {'common_cpp', 'inference_cpp', 'ea_cpp'}
    if 'indicator_cpp' in lock['components']:
        files += [(p, 'indicator_cpp') for p in (mf.workspace.path(lock,example_root,'indicators') if example_root else root / 'bin/indicators').glob(suffix)]
        required.add('indicator_cpp')
        chart = root / 'bin' / ('mt5sim_chart_replay_host.dll' if sys.platform == 'win32' else 'mt5sim_chart_replay_host.so')
        if not chart.is_file():
            raise ValueError('Missing chart replay host')
        files.append((chart, 'simulator_cpp'))
        required.add('simulator_cpp')
    if not required.issubset({key for _, key in files}):
        raise ValueError('Missing own runtime libraries for version inspection')
    for path, component in files:
        info = probe_library(path, root, timeout=120) if path in backend_files else probe_library(path, root)
        if info['version'] != lock['version'] or info['component'] != component or info['commit'] != lock['components'][component]['commit'] or info.get('lock_digest') != hashlib.sha256(json.dumps(lock, sort_keys=True, separators=(',', ':')).encode()).hexdigest():
            raise ValueError('Incorrect library Suite version/source: ' + str(path))
        rows.append({'file': str(path.relative_to(example_root) if example_root and path.is_relative_to(example_root) else path.relative_to(root)), **info, **({'backend': backend_files[path]} if path in backend_files else {})})
    return rows


if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--runtime',type=Path,required=True);parser.add_argument('--lock',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--example-root', type=Path)
    args=parser.parse_args();lock=json.loads(args.lock.read_text(encoding='utf-8'))
    spec=importlib.util.spec_from_file_location('mf',Path(__file__).with_name('marketforge.py'));module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    rows=verify(args.runtime.resolve(),lock,args.example_root.resolve() if args.example_root else None)
    args.output.write_text(json.dumps({'version':lock['version'],'lock_digest':module.digest(lock),'binaries':rows},indent=2),encoding='utf-8')
