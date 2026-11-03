import contextlib
import importlib.util
import io
import json
import ntpath
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'tools'/(name+'.py'))
    result=importlib.util.module_from_spec(spec);spec.loader.exec_module(result);return result
mf=load('marketforge');driver=load('validate_python_suite')

class PlatformCorrections(unittest.TestCase):
    def test_windows_different_drives_use_absolute_paths(self):
        self.assertEqual(mf.source_path('D:/a/suite/sources/common','C:/Users/runner/Temp/test',ntpath),r'D:\a\suite\sources\common')
        self.assertEqual(ntpath.normpath(mf.source_path('D:/a/suite/sources/common','D:/a/suite/config',ntpath)),r'..\sources\common')
        self.assertEqual(mf.source_path('d:/a/suite/source','D:/a/suite/config',ntpath),r'..\source')

    def test_manifest_matrix_metadata_and_installers_exclude_python315(self):
        value=mf.read(ROOT/'suite.json');self.assertEqual(value['python']['supported_versions'],['3.12','3.13','3.14'])
        lock=mf.freeze(value,'a'*40,lambda *_:'b'*40)
        matrix=json.loads(mf.outputs(lock)['python_matrix'])
        self.assertEqual(len(matrix['os'])*len(matrix['python'])*len(matrix['profile']),12)
        self.assertNotIn('3.15',matrix['python'])
        pack=load('package_suite')
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'python').mkdir()
            config={'version':lock['version'],'lock_digest':mf.digest(lock),'supported_versions':value['python']['supported_versions'],'entry_points':{}}
            pack.launchers(root,config,'linux')
            launcher=(root/'python/launch.sh').read_text()
            self.assertIn('python3.14',launcher);self.assertNotIn('python3.15',launcher)

    def test_command_is_forwarded_before_child_exit(self):
        # The child waits for its printed line to be observed by the parent.
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);ready=root/'ack';console=io.StringIO()
            class Sink:
                def write(self,text):
                    console.write(text)
                    if text.strip()=='child-ready':ready.write_text('observed')
                def flush(self):pass
            code="import time,sys; from pathlib import Path; print('child-ready',flush=True); p=Path(sys.argv[1]); deadline=time.monotonic()+3;\nwhile not p.exists() and time.monotonic()<deadline: time.sleep(.01)\nassert p.exists(),'parent buffered output until exit'"
            with contextlib.redirect_stdout(Sink()):
                driver.execute([sys.executable,'-X','utf8','-I','-c',code,ready],cwd=root,log=root/'commands.log',timeout=5)
            self.assertIn('child-ready',console.getvalue());self.assertIn('child-ready',(root/'commands.log').read_text())

    def test_timeout_terminates_command_and_removes_private_temp(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);start=time.monotonic()
            with self.assertRaisesRegex(RuntimeError,'timed out'):
                driver.execute([sys.executable,'-X','utf8','-I','-c','import time; time.sleep(60)'],cwd=root,log=root/'commands.log',timeout=.2)
            self.assertLess(time.monotonic()-start,10);self.assertEqual(list(root.glob('process-*')),[])
            self.assertIn('timed out',(root/'commands.log').read_text())

    def test_legacy_windows_console_does_not_break_utf8_logging(self):
        buffer=io.BytesIO();console=io.TextIOWrapper(buffer,encoding='cp1252')
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            with contextlib.redirect_stdout(console):
                driver.execute([sys.executable,'-X','utf8','-I','-c',"print('Grüße → 測試')"],cwd=root,log=root/'commands.log')
            self.assertIn('Grüße → 測試',(root/'commands.log').read_text(encoding='utf-8'))
            self.assertIn(b'\\u2192',buffer.getvalue())
        console.detach()

    def test_linux_unresolved_symbols_block_packaging_even_if_ldd_exits_zero(self):
        native=load('build_cpp_suite')
        for output in ('libmissing.so => not found','undefined symbol: brotli_fixture'):
            with self.assertRaisesRegex(ValueError,'unresolved symbols'):
                native.check_linux_linkage(Path('/runtime/bin/gui'),lambda *args,**kwargs:output)

    def test_capture_remains_machine_readable(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            result=driver.execute([sys.executable,'-X','utf8','-I','-c','import json; print(json.dumps({"ok":True}))'],cwd=root,log=root/'commands.log',capture=True)
            self.assertEqual(json.loads(result),{'ok':True})

if __name__=='__main__':unittest.main()
