"""Export only tracked producer source files from the pinned native checkouts."""
from pathlib import Path
import subprocess

COMPONENTS = {'ea': 'Experts', 'indicator': 'Indicators', 'inference': 'Inferences'}


def export(sources, destination):
    for component, folder in COMPONENTS.items():
        source = sources[component]
        target = destination / folder
        names = subprocess.check_output(['git', 'ls-tree', '-r', '--name-only', '-z', 'HEAD'], cwd=source).decode('utf-8').split('\0')
        for name in filter(None, names):
            relative = Path(name)
            if relative.is_absolute() or '..' in relative.parts:
                raise ValueError('Unsafe source path: ' + name)
            if relative.parts[0] not in ('src', 'include', 'cmake', 'tests', 'tools', 'docs', 'Indicators', 'Experts') and relative.name not in ('CMakeLists.txt', 'CMakePresets.json', 'README.md', 'LICENSE', 'LICENSE.md', 'NOTICE'):
                continue
            # Read the committed object, not an altered working tree or build output.
            data = subprocess.check_output(['git', 'show', 'HEAD:' + name], cwd=source)
            if component == 'indicator':
                # Preserve the producer hierarchy without an installed Examples folder.
                relative = Path(*('MetaQuotes' if part == 'Examples' else part for part in relative.parts))
                if relative.suffix.lower() in ('.cpp', '.hpp', '.h', '.py', '.cmake', '.txt', '.md', '.tsv', '.json'):
                    data = data.replace(b'Indicators/Examples', b'Indicators/MetaQuotes')
            file = target / relative
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_bytes(data)
        if not (target / 'CMakeLists.txt').is_file() or not any(target.rglob('*.cpp')):
            raise ValueError('Incomplete example source tree: ' + component)


def configure_program_project(target, sdk, family='lightgbm'):
    """Use the relocated SDK instead of producer-specific qualification presets."""
    import json
    # Preserve the producer CMake target list, but remove its dependency on a
    # sibling checkout or the original vcpkg installation.
    project = target / 'CMakeLists.txt'
    text = project.read_text(encoding='utf-8')
    anchor = 'set(CMAKE_CXX_STANDARD 23)'
    if anchor not in text:
        raise ValueError('Missing producer CMake configuration anchor: ' + str(project))
    text = text.replace(anchor, '''if(NOT DEFINED MARKETFORGE_SDK_ROOT)
    set(MARKETFORGE_SDK_ROOT "$ENV{MARKETFORGE_SDK_ROOT}")
endif()
include("${MARKETFORGE_SDK_ROOT}/cmake/MarketForgeSDK.cmake")
set(MT5_INFERENCE_INCLUDE_DIR "${MARKETFORGE_SDK_ROOT}/inference/${MARKETFORGE_INFERENCE_BACKEND}/include")
''' + anchor, 1)
    project.write_text(text, encoding='utf-8')
    presets = json.loads((sdk / 'examples/CMakePresets.json').read_text(encoding='utf-8'))
    for preset in presets['configurePresets']:
        preset['cacheVariables'].update(BUILD_TESTING='OFF', MARKETFORGE_INFERENCE_BACKEND=family)
    presets.pop('testPresets', None)
    (target / 'CMakePresets.json').write_text(json.dumps(presets, indent=2)+'\n', encoding='utf-8')
