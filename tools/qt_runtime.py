"""Qt SDK acquisition and minimal desktop runtime deployment for the Suite."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import struct
import sys
import urllib.request

ROOT=Path(__file__).resolve().parents[1]

def settings(lock):
    return lock['build']['qt']


def sdk_root(lock,cache):
    qt=settings(lock)
    return cache/qt['version']/('msvc2022_64' if sys.platform=='win32' else 'gcc_64')


def linux_runtime_packages():
    packages=json.loads((ROOT/'cpp/qt-linux-runtime-packages.json').read_text(encoding='utf-8'))
    if not isinstance(packages,list) or not packages or len(set(packages))!=len(packages) or any(
            not isinstance(name,str) or not re.fullmatch(r'[a-z0-9][a-z0-9+.-]*',name) for name in packages):
        raise ValueError('Invalid Qt Linux runtime package list')
    return packages


def install_linux_runtime():
    if sys.platform!='linux':raise ValueError('Linux runtime installation requires Linux')
    subprocess.run(['sudo','apt-get','install','-y','--no-install-recommends',*linux_runtime_packages()],check=True)


def check_linux_runtime(root):
    """Check the actual deployed plugin subset before expensive native builds."""
    if sys.platform!='linux':raise ValueError('Qt Linux preflight requires Linux')
    root=Path(root).resolve()
    files=[root/'lib'/('libQt6'+name+'.so.6') for name in ('Core','Gui','Widgets')]
    files += [root/'plugins/platforms'/name for name in ('libqxcb.so','libqoffscreen.so','libqminimal.so')]
    for group in ('imageformats','xcbglintegrations'):files+=sorted((root/'plugins'/group).glob('*.so'))
    missing=[str(file) for file in files if not file.is_file()]
    if missing:raise ValueError('Qt SDK runtime files missing: '+', '.join(missing))
    environment=os.environ.copy();environment.pop('LD_PRELOAD',None)
    environment['LD_LIBRARY_PATH']=str(root/'lib')
    problems=[]
    for file in files:
        result=subprocess.run(['ldd','-r',str(file)],env=environment,capture_output=True,text=True,
                              encoding='utf-8',errors='replace',timeout=30)
        output=result.stdout+result.stderr
        if result.returncode or 'not found' in output or 'undefined symbol:' in output:
            problems.append(str(file)+'\n'+output)
        else:print('Qt runtime preflight OK:',file.name,flush=True)
    if problems:
        raise RuntimeError('Qt runtime preflight failed before component builds. Check Linux prerequisites:\n'+'\n'.join(problems))
    return files


def install(lock,cache):
    qt=settings(lock);root=sdk_root(lock,cache)
    if not (root/'lib/cmake/Qt6/Qt6Config.cmake').is_file() or (sys.platform!='win32' and not list((root/'lib').glob('libicui18n.so.*'))):
        subprocess.run([sys.executable,'-m','pip','install','--disable-pip-version-check','aqtinstall=='+qt['aqtinstall']],check=True)
        host='windows' if sys.platform=='win32' else 'linux'
        arch='win64_msvc2022_64' if sys.platform=='win32' else 'linux_gcc_64'
        subprocess.run([sys.executable,'-m','aqt','install-qt',host,'desktop',qt['version'],arch,
                        '--archives','qtbase',*(['icu'] if host=='linux' else []),'--outputdir',str(cache)],check=True)
    if not (root/'lib/cmake/Qt6/Qt6Config.cmake').is_file():raise ValueError('Qt SDK is incomplete: '+str(root))
    notices=cache/'licenses'/qt['version'];notices.mkdir(parents=True,exist_ok=True)
    complete=notices/'.complete'
    if not complete.is_file():
        # Retain the exact qtbase release's license texts with redistributed Qt.
        url='https://api.github.com/repos/qt/qtbase/contents/LICENSES?ref=v'+qt['version']
        headers={'User-Agent':'MarketForge-build'}
        if os.environ.get('GH_TOKEN'):headers['Authorization']='Bearer '+os.environ['GH_TOKEN']
        with urllib.request.urlopen(urllib.request.Request(url,headers=headers),timeout=60) as stream:files=json.load(stream)
        files=[file for file in files if file['type']=='file' and re.fullmatch(r'[A-Za-z0-9_.+-]+',file['name'])]
        if len(files)<2:raise ValueError('Qt license inventory is incomplete')
        def fetch(file):
            target=notices/file['name']
            if target.is_file() and target.stat().st_size:return
            source='https://raw.githubusercontent.com/qt/qtbase/v'+qt['version']+'/LICENSES/'+file['name']
            with urllib.request.urlopen(source,timeout=60) as stream:target.write_bytes(stream.read())
        with ThreadPoolExecutor(max_workers=4) as pool:list(pool.map(fetch,files))
        (notices/'SOURCE.txt').write_text('Qt '+qt['version']+'\nhttps://download.qt.io/official_releases/qt/'+'.'.join(qt['version'].split('.')[:2])+'/'+qt['version']+'/single/\nDynamically linked Qt libraries are deployed next to the application; they can be replaced with compatible modified libraries.\n',encoding='utf-8')
        complete.write_text(qt['version'])
    if os.environ.get('GITHUB_ENV'):
        with Path(os.environ['GITHUB_ENV']).open('a',encoding='utf-8') as stream:
            stream.write('MARKETFORGE_QT_ROOT='+str(root.resolve())+'\n')
            stream.write('MARKETFORGE_QT_LICENSES='+str(notices.resolve())+'\n')
    print(root)
    return root


WINDOWS_STYLE_PLUGINS=('qmodernwindowsstyle.dll','qwindowsvistastyle.dll')
WINDOWS_NATIVE_STYLES={'windowsvista','windows11'}


def verify_windows_gui(runtime):
    """Reject console-subsystem GUI and missing native style before packaging."""
    binary=runtime/'bin/mt5sim-gui.exe'
    with binary.open('rb') as stream:
        header=stream.read(64)
        if len(header)!=64 or header[:2]!=b'MZ':raise ValueError('Invalid Windows simulator executable')
        stream.seek(struct.unpack_from('<I',header,60)[0])
        pe=stream.read(94)
    if len(pe)!=94 or pe[:4]!=b'PE\0\0' or struct.unpack_from('<H',pe,24)[0] not in (0x10b,0x20b):
        raise ValueError('Invalid Windows simulator PE header')
    if struct.unpack_from('<H',pe,24+68)[0]!=2:
        raise ValueError('Simulator GUI must use the Windows GUI subsystem')
    styles=runtime/'bin/plugins/styles'
    if not any((styles/name).is_file() for name in WINDOWS_STYLE_PLUGINS):
        raise ValueError('Windows native Qt style plugin missing')


def verify_gui_probe(output,windows,desktop=False):
    fields=dict(line.split('=',1) for line in output.splitlines() if '=' in line)
    expected='windows' if windows else ('xcb' if desktop else 'offscreen')
    if fields.get('platform')!=expected or fields.get('window')!='shown':
        raise ValueError('GUI startup probe did not show a window on '+expected+': '+output)
    if windows and fields.get('style','').lower() not in WINDOWS_NATIVE_STYLES:
        raise ValueError('GUI did not select a native Windows style: '+output)
    return fields


def deploy(root,runtime,run):
    binary=runtime/'bin';windows=sys.platform=='win32'
    if windows:
        run([root/'bin/windeployqt.exe','--release','--no-translations','--no-opengl-sw','--no-compiler-runtime',
             '--dir',binary,'--plugindir',binary/'plugins',binary/'mt5sim-gui.exe'])
        # windeployqt selects desktop plugins; our headless smoke additionally
        # needs the offscreen plugin from this exact, pinned SDK.
        source=root/'plugins/platforms/qoffscreen.dll'
        if not source.is_file():raise ValueError('Qt SDK offscreen platform plugin missing: '+str(source))
        platforms=binary/'plugins/platforms';platforms.mkdir(parents=True,exist_ok=True)
        shutil.copy2(source,platforms/source.name)
        styles=binary/'plugins/styles';styles.mkdir(parents=True,exist_ok=True)
        # Qt 6.8 uses qmodernwindowsstyle; retain the older plugin name for
        # historical SDKs. Deployment must not silently fall back to Fusion.
        for name in WINDOWS_STYLE_PLUGINS:
            source=root/'plugins/styles'/name
            if source.is_file():shutil.copy2(source,styles/name)
        if not any((styles/name).is_file() for name in WINDOWS_STYLE_PLUGINS):
            raise ValueError('Pinned Qt SDK has no native Windows style plugin')
        redist=os.environ.get('VCToolsRedistDir')
        if not redist:raise ValueError('VCToolsRedistDir is missing; cannot package the MSVC runtime')
        crt=list((Path(redist)/'x64').glob('Microsoft.VC*.CRT/*.dll'))
        if not crt:raise ValueError('MSVC x64 CRT redistributable DLLs were not found')
        for library in crt:shutil.copy2(library,binary/library.name)
    else:
        platforms=binary/'plugins/platforms';platforms.mkdir(parents=True,exist_ok=True)
        for name in ('libqxcb.so','libqoffscreen.so','libqminimal.so'):
            shutil.copy2(root/'plugins/platforms'/name,platforms/name)
        for group in ('xcbglintegrations','imageformats'):
            source=root/'plugins'/group
            if source.is_dir():shutil.copytree(source,binary/'plugins'/group,dirs_exist_ok=True)
    (binary/'qt.conf').write_text('[Paths]\nPrefix=..\nPlugins=bin/plugins\n',encoding='utf-8')
    required=binary/'plugins/platforms'/('qwindows.dll' if windows else 'libqxcb.so')
    if not required.is_file():raise ValueError('Qt desktop platform plugin missing: '+str(required))
    offscreen=binary/'plugins/platforms'/('qoffscreen.dll' if windows else 'libqoffscreen.so')
    if not offscreen.is_file():raise ValueError('Qt offscreen platform plugin missing')
    licenses=Path(os.environ.get('MARKETFORGE_QT_LICENSES',''))
    if not (licenses/'.complete').is_file():raise ValueError('Qt license inventory missing; run qt_runtime.py install first')
    shutil.copytree(licenses,runtime/'licenses/qt',ignore=shutil.ignore_patterns('.complete'))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=('install','install-linux-runtime','check-linux'))
    parser.add_argument('--cache',type=Path)
    parser.add_argument('--lock',type=Path,default=ROOT/'.marketforge/lock.json')
    args=parser.parse_args()
    if args.command=='install-linux-runtime':install_linux_runtime()
    else:
        if args.cache is None:parser.error('--cache is required for '+args.command)
        lock=json.loads(args.lock.read_text(encoding='utf-8'));cache=args.cache.resolve()
        if args.command=='install':install(lock,cache)
        else:check_linux_runtime(sdk_root(lock,cache))
