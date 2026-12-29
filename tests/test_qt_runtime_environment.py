from component_metadata_fixture import workspace_loader
import contextlib
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def load(name):
    spec=importlib.util.spec_from_file_location(name,ROOT/'tools'/(name+'.py'))
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module);return module
qt=load('qt_runtime');driver=load('build_cpp_suite');package=load('package_suite')

class QtRuntimeEnvironmentTests(unittest.TestCase):
    def fixture(self,root):
        files=[root/'lib'/('libQt6'+name+'.so.6') for name in ('Core','Gui','Widgets')]
        files += [root/'plugins/platforms'/name for name in ('libqxcb.so','libqoffscreen.so','libqminimal.so')]
        for file in files:file.parent.mkdir(parents=True,exist_ok=True);file.write_bytes(b'fixture')
        return files

    def test_windows_ctest_path_contains_pinned_qt_after_own_dependencies(self):
        base={'PATH':'system;tools','CUSTOM':'keep'}
        env=driver.native_environment(Path('prefix'),Path('deps'),Path('Qt/6.8.3'),True,base)
        folders=env['PATH'].split(';')
        self.assertEqual(folders[:5],[str(Path(x)) for x in ('prefix/bin','prefix/lib','deps/bin','deps/lib','Qt/6.8.3/bin')])
        self.assertEqual(folders[5:],['system','tools']);self.assertEqual(base,{'PATH':'system;tools','CUSTOM':'keep'})
        self.assertEqual(env['CUSTOM'],'keep')

    def test_actual_build_commands_inherit_the_qt_test_path(self):
        value=driver.config()
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'cpp').mkdir();shutil.copy2(ROOT/'cpp/vcpkg.json',root/'cpp/vcpkg.json')
            driver.mf.write(root / ".marketforge/lock.json", driver.mf.freeze(driver.mf.read(ROOT / "suite.json"), "a"*40, lambda *_: "b"*40, workspace_loader=workspace_loader(driver.mf)))
            qt_root=root/'pinned Qt'
            def command(args,**kwargs):
                if args==['cmake','--version']:
                    self.assertIn(str(qt_root/'bin'),kwargs['env']['PATH'].split(';'))
                    return subprocess.CompletedProcess(args,42)
                self.assertEqual(args,['git','rev-parse','HEAD'])
                name=Path(kwargs['cwd']).name
                sha=value['dependencies'].get(name,value['sources'].get(name,{}).get('ref'))
                return subprocess.CompletedProcess(args,0,stdout=sha+'\n')
            with patch.object(driver,'ROOT',root),patch.object(driver,'config',return_value=value),patch.object(driver.sys,'platform','win32'),patch.dict(os.environ,{'MARKETFORGE_QT_ROOT':str(qt_root)}),patch.object(driver.shutil,'which',return_value=str(root/'cl.exe')),patch.object(driver.subprocess,'run',side_effect=command):
                with self.assertRaisesRegex(RuntimeError,'Command failed [(]42[)]'):driver.build()

    def test_linux_policy_is_shared_by_runner_and_deb(self):
        required={'libxcb-icccm4','libxcb-keysyms1','libxcb-shape0','libxcb-image0','libxcb-render-util0','libxcb-cursor0','libxkbcommon-x11-0'}
        names=qt.linux_runtime_packages()
        self.assertTrue(required.issubset(names));self.assertEqual(len(names),len(set(names)))
        self.assertEqual(package.qt.linux_runtime_packages(),names)
        workflow=(ROOT/'.github/workflows/build-cpp.yml').read_text()
        self.assertIn('qt_runtime.py install-linux-runtime',workflow)
        self.assertIn('qt_runtime.py check-linux',workflow)
        self.assertLess(workflow.index('qt_runtime.py check-linux'),workflow.index('tools/build_cpp_suite.py build'))

    def test_runtime_install_uses_exact_policy_and_propagates_apt_failures(self):
        with patch.object(qt.sys,'platform','linux'),patch.object(qt.subprocess,'run') as run:
            qt.install_linux_runtime()
            self.assertEqual(run.call_args.args[0],['sudo','apt-get','install','-y','--no-install-recommends',*qt.linux_runtime_packages()])
            self.assertTrue(run.call_args.kwargs['check'])
        with patch.object(qt.sys,'platform','linux'),patch.object(qt.subprocess,'run',side_effect=subprocess.CalledProcessError(100,['apt-get'])):
            with self.assertRaises(subprocess.CalledProcessError):qt.install_linux_runtime()

    def test_linux_preflight_detects_missing_xcb_even_if_ldd_exits_zero(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);files=self.fixture(root)
            def ldd(args,**kwargs):
                self.assertEqual(args[:2],['ldd','-r'])
                self.assertEqual(kwargs['env']['LD_LIBRARY_PATH'],str(root.resolve()/'lib'))
                self.assertNotIn('LD_PRELOAD',kwargs['env'])
                output='libxcb-icccm.so.4 => not found' if str(args[-1]).endswith('libqxcb.so') else 'resolved'
                return subprocess.CompletedProcess(args,0,stdout=output,stderr='')
            with patch.object(qt.sys,'platform','linux'),patch.object(qt.subprocess,'run',side_effect=ldd) as run,contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(RuntimeError,'libxcb-icccm'):qt.check_linux_runtime(root)
                self.assertEqual(run.call_count,len(files))

    def test_preflight_checks_only_deployed_plugins_and_preserves_global_env(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);self.fixture(root)
            (root/'plugins/platforms/libqeglfs.so').write_bytes(b'not deployed')
            with patch.object(qt.sys,'platform','linux'),patch.object(qt.subprocess,'run',return_value=subprocess.CompletedProcess([],0,stdout='resolved',stderr='')) as run,patch.dict(os.environ,{'LD_LIBRARY_PATH':'original','LD_PRELOAD':'original-preload'}),contextlib.redirect_stdout(io.StringIO()):
                checked=qt.check_linux_runtime(root)
                self.assertNotIn('libqeglfs.so',[p.name for p in checked])
                self.assertEqual(os.environ['LD_LIBRARY_PATH'],'original')
                self.assertEqual(os.environ['LD_PRELOAD'],'original-preload')
                self.assertEqual(run.call_count,6)

    @unittest.skipUnless(sys.platform=='linux' and shutil.which('cc') and shutil.which('ldd'),'Linux ELF tools required')
    def test_actual_elf_preflight_fails_when_sdk_dependency_disappears(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);files=self.fixture(root);source=root/'probe.c'
            source.write_text('int qt_probe(void){return 42;}')
            leaf=root/'lib/libmarketforge_qt_probe.so'
            subprocess.run(['cc','-shared','-fPIC','-Wl,-soname,libmarketforge_qt_probe.so',source,'-o',leaf],check=True)
            source.write_text('extern int qt_probe(void); int wrapper(void){return qt_probe();}')
            for file in files:
                subprocess.run(['cc','-shared','-fPIC',source,'-L'+str(root/'lib'),'-lmarketforge_qt_probe','-o',file],check=True)
            with contextlib.redirect_stdout(io.StringIO()):qt.check_linux_runtime(root)
            leaf.unlink()
            with contextlib.redirect_stdout(io.StringIO()):
                with self.assertRaisesRegex(RuntimeError,'libmarketforge_qt_probe.so'):qt.check_linux_runtime(root)

if __name__=='__main__':unittest.main()
