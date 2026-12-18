"""Regression coverage for native loader isolation and headless Qt deployment."""
import ctypes
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]

def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT/'tools'/f'{name}.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

versions = load('verify_cpp_versions')
qt = load('qt_runtime')

class NativeProbeTests(unittest.TestCase):
    def test_probe_is_isolated_and_reports_failures(self):
        with patch.object(versions.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, '{"version":"v1"}', '')) as run:
            self.assertEqual(versions.probe_library(Path('component.so'), ROOT), {'version':'v1'})
            args = run.call_args.args[0]
            self.assertEqual(args[1:7], ['-X', 'utf8', '-I', '-S', '-c', versions.LIBRARY_PROBE])
            self.assertEqual(run.call_args.kwargs['timeout'], 30)
        with patch.object(versions.subprocess, 'run', return_value=subprocess.CompletedProcess([], 1, '', 'missing dependency')):
            with self.assertRaisesRegex(RuntimeError, 'component.so.*'):
                versions.probe_library(Path('component.so'), ROOT)
        with patch.object(versions.subprocess, 'run', return_value=subprocess.CompletedProcess([], 0, 'null', '')):
            with self.assertRaisesRegex(ValueError, 'Invalid native version metadata'):
                versions.probe_library(Path('component.so'), ROOT)

    def test_version_commit_component_and_digest_remain_enforced(self):
        with tempfile.TemporaryDirectory() as tmp:
            # Match verify(), which resolves Windows short names/junctions.
            root=Path(tmp).resolve()
            folder=root/('bin' if sys.platform=='win32' else 'lib')
            folder.mkdir(parents=True)
            eas=root/'bin/eas';eas.mkdir(parents=True)
            suffix='.dll' if sys.platform=='win32' else '.so'
            files=[(folder/('mt5_trading_common'+suffix),'common_cpp'),
                   (folder/('mt5_inference'+suffix),'inference_cpp'),
                   (eas/('model_inference_ea'+suffix),'ea_cpp')]
            for path,_ in files:path.touch()
            lock={'version':'v1.0.0-rc1','components':{key:{'commit':'a'*40} for _,key in files}}
            digest=hashlib.sha256(json.dumps(lock,sort_keys=True,separators=(',',':')).encode()).hexdigest()
            def info(path, runtime):
                component=next(key for file,key in files if file==path)
                return {'version':lock['version'],'commit':'a'*40,'component':component,'lock_digest':digest}
            completed=subprocess.CompletedProcess([],0,lock['version']+'\n','')
            with patch.object(versions.subprocess,'run',return_value=completed),patch.object(versions,'probe_library',side_effect=info):
                self.assertEqual(len(versions.verify(root,lock)),6)
            for field in ('version','commit','component','lock_digest'):
                def wrong(path,runtime,field=field):
                    value=info(path,runtime);value[field]='incorrect';return value
                with self.subTest(field=field),patch.object(versions.subprocess,'run',return_value=completed),patch.object(versions,'probe_library',side_effect=wrong):
                    with self.assertRaisesRegex(ValueError,'Incorrect library Suite version/source'):
                        versions.verify(root,lock)

    @unittest.skipUnless(sys.platform.startswith('linux') and shutil.which('cc'), 'ELF compiler required')
    def test_same_soname_in_parent_cannot_contaminate_probe(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            def library(folder, value):
                folder.mkdir()
                (folder/'crypto.c').write_text(f'int suite_crypto_probe(void) {{return {value};}}')
                (folder/'exports.map').write_text('MARKETFORGE_TEST_'+str(value)+' { global: suite_crypto_probe; local: *; };')
                subprocess.run(['cc','-shared','-fPIC',str(folder/'crypto.c'),'-Wl,-soname,libmarketforge_probe_crypto.so.3',f'-Wl,--version-script={folder / "exports.map"}','-o',str(folder/'libmarketforge_probe_crypto.so.3')],check=True,capture_output=True)
                metadata = json.dumps({'version':str(value)})
                (folder/'component.c').write_text('extern int suite_crypto_probe(void);\nconst char *marketforge_build_info(void) {return suite_crypto_probe() == '+str(value)+' ? '+json.dumps(metadata)+' : "{}";}')
                out=folder/'component.so'
                subprocess.run(['cc','-shared','-fPIC',str(folder/'component.c'),f'-L{folder}','-l:libmarketforge_probe_crypto.so.3','-Wl,-rpath,$ORIGIN','-o',str(out)],check=True,capture_output=True)
                return out
            first=library(root/'first', 33)
            second=library(root/'second', 44)
            # Parent has an incompatible library with the same SONAME already loaded.
            handle=ctypes.CDLL(str(first.parent/'libmarketforge_probe_crypto.so.3'))
            with self.assertRaisesRegex(OSError, 'MARKETFORGE_TEST_44'):
                ctypes.CDLL(str(second))
            self.assertEqual(versions.probe_library(first,root), {'version':'33'})
            self.assertEqual(versions.probe_library(second,root), {'version':'44'})
            self.assertIsNotNone(handle)

class OffscreenDeploymentTests(unittest.TestCase):
    def deploy(self, root, include_source):
        sdk=root/'sdk'; runtime=root/'runtime'; binary=runtime/'bin'
        binary.mkdir(parents=True)
        platforms=sdk/'plugins/platforms';platforms.mkdir(parents=True)
        if include_source:(platforms/'qoffscreen.dll').write_bytes(b'pinned-offscreen')
        styles=sdk/'plugins/styles';styles.mkdir()
        (styles/'qmodernwindowsstyle.dll').write_bytes(b'pinned-native-style')
        redist=root/'redist';crt=redist/'x64/Microsoft.VC143.CRT';crt.mkdir(parents=True)
        (crt/'vcruntime140.dll').write_bytes(b'crt')
        licenses=root/'notices';licenses.mkdir();(licenses/'.complete').touch()
        def run(command):
            self.assertEqual(command[0],sdk/'bin/windeployqt.exe')
            target=binary/'plugins/platforms';target.mkdir(parents=True)
            (target/'qwindows.dll').write_bytes(b'desktop')
        with patch.object(qt.sys,'platform','win32'), patch.dict(os.environ, {'VCToolsRedistDir':str(redist),'MARKETFORGE_QT_LICENSES':str(licenses)}):
            qt.deploy(sdk,runtime,run)
        return runtime

    def test_copies_sdk_offscreen_even_when_windeployqt_omits_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime=self.deploy(Path(tmp),True)
            self.assertEqual((runtime/'bin/plugins/platforms/qoffscreen.dll').read_bytes(),b'pinned-offscreen')
            self.assertTrue((runtime/'bin/vcruntime140.dll').is_file())
            self.assertEqual((runtime/'bin/plugins/styles/qmodernwindowsstyle.dll').read_bytes(),b'pinned-native-style')
            self.assertTrue((runtime/'bin/qt.conf').is_file())

    def test_missing_sdk_plugin_has_source_path(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            with self.assertRaises(ValueError) as raised:
                self.deploy(root,False)
            self.assertEqual(str(raised.exception),
                'Qt SDK offscreen platform plugin missing: '+str(root/'sdk/plugins/platforms/qoffscreen.dll'))

if __name__ == '__main__':unittest.main()
