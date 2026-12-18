"""Compile the complete public SDK and each EA before expensive native builds.

No subprocess stops the remaining checks. A failed producer is never installed.
Logs and JSON survive a failed audit. This tool does not link or run DLLs.
"""
import argparse
import json
from pathlib import Path
import subprocess
import sys


def cases(sdk, ea, windows):
    result = []
    for header in sorted(sdk.rglob('*')):
        if header.suffix in ('.h', '.hpp'):
            name = header.relative_to(sdk).as_posix()
            result.append(("header/" + name, '#include <' + name + '>\n', False, None))
    for source in sorted(ea.glob('*.cpp')):
        result.append(("ea/" + source.name, None, False, source))
    if windows:
        # Native integrations consume the plain runtime table, not the global
        # MQL wrappers (GetLastError/GetTickCount are also real Win32 functions).
        result.append(("windows/native-runtime-table", '#include <windows.h>\n#include <mt5sim/program_api.h>\n', False, None))
        result.append(("windows/reject-native-global-mix", '#include <windows.h>\n#include <mt5sim/mql5/common.hpp>\n', True, None))
        result.append(("windows/reject-native-file-mix", '#include <windows.h>\n#include <mt5sim/mql5/files.hpp>\n', True, None))
    return result


def check(sdk, ea, inference, includes, output, compiler, windows):
    output.mkdir(parents=True, exist_ok=True)
    include_dirs = [sdk, inference, *includes]
    if windows:
        flags = [compiler, '/nologo', '/std:c++latest', '/EHsc', '/Zs', '/utf-8', '/bigobj',
                 '/DNOMINMAX', '/DWIN32_LEAN_AND_MEAN', '/DMT5SIM_BUILDING_PROGRAM=1']
        flags += ['/I' + str(p) for p in include_dirs]
    else:
        flags = [compiler, '-std=c++23', '-fsyntax-only', '-DMT5SIM_BUILDING_PROGRAM=1']
        flags += ['-I' + str(p) for p in include_dirs]
    rows = []
    for index, (name, text, negative, source) in enumerate(cases(sdk, ea, windows)):
        if source is None:
            source = output / f'probe-{index:03}.cpp'
            source.write_text(text, encoding='utf-8')
        log = output / f'probe-{index:03}.log'
        try:
            completed = subprocess.run([*flags, str(source)], cwd=output, capture_output=True,
                                       text=True, encoding='utf-8', errors='replace', timeout=180)
            diagnostics = completed.stdout + completed.stderr
            # Negative test must fail for our deliberate boundary diagnostic,
            # not due to arbitrary missing Windows headers or dependencies.
            ok = (completed.returncode != 0 and 'global MQL5 SDK' in diagnostics) if negative else completed.returncode == 0
            row = {'case': name, 'ok': ok, 'returncode': completed.returncode,
                   'expected_failure': negative, 'log': log.name}
        except (OSError, subprocess.TimeoutExpired) as error:
            diagnostics = str(error)
            row = {'case': name, 'ok': False, 'error': str(error), 'log': log.name}
        log.write_text(diagnostics, encoding='utf-8')
        rows.append(row)
        print(('PASS ' if row['ok'] else 'FAIL ') + name, flush=True)
    (output / 'sdk-preflight.json').write_text(json.dumps(rows, indent=2), encoding='utf-8')
    failed = [row['case'] for row in rows if not row['ok']]
    if failed:
        raise RuntimeError(f'SDK/EA preflight failed ({len(failed)}/{len(rows)}); '
                           f'inspect {output / "sdk-preflight.json"}. Cases: {", ".join(failed)}')
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sdk-include', type=Path, required=True)
    parser.add_argument('--ea-source', type=Path, required=True)
    parser.add_argument('--inference-include', type=Path, required=True)
    parser.add_argument('--include', type=Path, action='append', default=[])
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--compiler', default='cl' if sys.platform == 'win32' else 'c++')
    args = parser.parse_args()
    for path in [args.sdk_include, args.ea_source, args.inference_include, *args.include]:
        if not path.is_dir():
            parser.error(f'Include/source directory does not exist: {path}')
    if not list(args.sdk_include.rglob('*.hpp')) or not list(args.ea_source.glob('*.cpp')):
        parser.error('SDK headers and EA sources must not be empty')
    check(args.sdk_include.resolve(), args.ea_source.resolve(), args.inference_include.resolve(),
          [p.resolve() for p in args.include], args.output.resolve(), args.compiler, sys.platform == 'win32')


if __name__ == '__main__':
    main()
