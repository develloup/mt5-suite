"""Qt SDK acquisition and minimal desktop runtime deployment for the Suite."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import urllib.request

ROOT=Path(__file__).resolve().parents[1]

def settings(lock):
    return lock['build']['qt']


def sdk_root(lock,cache):
    qt=settings(lock)
    return cache/qt['version']/('msvc2022_64' if sys.platform=='win32' else 'gcc_64')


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


def deploy(root,runtime,run):
    binary=runtime/'bin';windows=sys.platform=='win32'
    if windows:
        run([root/'bin/windeployqt.exe','--release','--no-translations','--no-opengl-sw','--no-compiler-runtime',
             '--dir',binary,'--plugindir',binary/'plugins',binary/'mt5sim-gui.exe'])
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
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=('install',));parser.add_argument('--cache',type=Path,required=True)
    parser.add_argument('--lock',type=Path,default=ROOT/'.marketforge/lock.json');args=parser.parse_args()
    install(json.loads(args.lock.read_text(encoding='utf-8')),args.cache.resolve())
