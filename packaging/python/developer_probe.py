"""Probe the actual initialized developer shell, without installing anything."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import runpy
from types import SimpleNamespace
import tempfile


def probe():
    root=Path(__file__).resolve().parent
    config=json.loads((root/"distribution.json").read_text(encoding="utf-8")) if (root/"distribution.json").is_file() else {}
    workspace=SimpleNamespace(**runpy.run_path(str(root/"workspace_layout.py")))
    ready = os.environ.get('MF_MSVC_READY') == '1'
    result = dict(prefix=sys.prefix, virtual_env=os.environ.get('VIRTUAL_ENV'),
                  cwd=os.getcwd(), root=os.environ.get(workspace.root_environment(config)),
                  store=os.environ.get(workspace.environment_name(config,'market_store')), models=os.environ.get(workspace.environment_name(config,'models')),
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
