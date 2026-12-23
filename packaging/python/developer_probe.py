"""Probe the actual initialized developer shell, without installing anything."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


def probe():
    ready = os.environ.get('MF_MSVC_READY') == '1'
    result = dict(prefix=sys.prefix, virtual_env=os.environ.get('VIRTUAL_ENV'),
                  cwd=os.getcwd(), root=os.environ.get('MT5_ROOT'),
                  store=os.environ.get('MT5_STORE'), models=os.environ.get('MT5_MODELS_ROOT'),
                  sdk=os.environ.get('MARKETFORGE_SDK_ROOT'), isolated=sys.prefix != sys.base_prefix,
                  msvc_ready=ready, compiler_probe=False)
    if ready:
        compiler = shutil.which('cl.exe')
        if not compiler:
            raise RuntimeError('MSVC initialization did not provide cl.exe')
        with tempfile.TemporaryDirectory(prefix='marketforge-msvc-') as directory:
            work = Path(directory)
            (work/'probe.cpp').write_text('#include <cstddef>\nstatic_assert(sizeof(void*) == 8);\nint main() { return 0; }\n')
            subprocess.run([compiler, '/nologo', '/std:c++latest', '/MD', '/EHsc',
                            'probe.cpp', '/Fe:probe.exe'], cwd=work, check=True, stdout=sys.stderr)
            subprocess.run([str(work/'probe.exe')], cwd=work, check=True, stdout=sys.stderr)
        result['compiler_probe'] = True
    return result


if __name__ == '__main__':
    print(json.dumps(probe()))
