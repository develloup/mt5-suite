"""Inspect the actual relocated binaries; never infer versions from filenames."""
import argparse
import ctypes
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys


def verify(root, lock):
    handles = []
    if sys.platform == 'win32': handles.append(os.add_dll_directory(str(root / 'bin')))
    rows = []
    try:
        for name in ('mt5sim-cpp', 'mt5sim-gui', 'mt5-inference-cli'):
            path = root / 'bin' / (name + ('.exe' if sys.platform == 'win32' else ''))
            result = subprocess.run([str(path), '--version'], check=True, capture_output=True, text=True, encoding='utf-8')
            if result.stdout.strip() != lock['version']: raise ValueError('Incorrect executable Suite version: ' + str(path))
            rows.append({'file': str(path.relative_to(root)), 'version': result.stdout.strip()})
        folder = root / ('bin' if sys.platform == 'win32' else 'lib')
        suffix = '*.dll' if sys.platform == 'win32' else '*.so*'
        files = [(p, 'common_cpp') for p in folder.glob('*mt5_trading_common*') if p.is_file() and (p.suffix == '.dll' or '.so' in p.name)]
        files += [(p, 'inference_cpp') for p in folder.glob('*mt5_inference*') if p.is_file() and (p.suffix == '.dll' or '.so' in p.name)]
        files += [(p, 'ea_cpp') for p in (root / 'bin/eas').glob(suffix)]
        if not {'common_cpp','inference_cpp','ea_cpp'}.issubset({key for _, key in files}):
            raise ValueError('Missing own runtime libraries for version inspection')
        for path, component in files:
            library = ctypes.CDLL(str(path)); function = library.marketforge_build_info
            function.restype = ctypes.c_char_p
            info = json.loads(function().decode('utf-8'))
            if info['version'] != lock['version'] or info['component'] != component or info['commit'] != lock['components'][component]['commit'] or info.get('lock_digest') != hashlib.sha256(json.dumps(lock, sort_keys=True, separators=(',', ':')).encode()).hexdigest():
                raise ValueError('Incorrect library Suite version/source: ' + str(path))
            rows.append({'file': str(path.relative_to(root)), **info})
        return rows
    finally:
        for handle in handles: handle.close()


if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--runtime',type=Path,required=True);parser.add_argument('--lock',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();lock=json.loads(args.lock.read_text(encoding='utf-8'))
    spec=importlib.util.spec_from_file_location('mf',Path(__file__).with_name('marketforge.py'));module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    rows=verify(args.runtime.resolve(),lock)
    args.output.write_text(json.dumps({'version':lock['version'],'lock_digest':module.digest(lock),'binaries':rows},indent=2),encoding='utf-8')
