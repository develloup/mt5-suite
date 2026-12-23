"""Managed paths, relocation and development isolation."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module

package=load('package_suite',ROOT/'tools/package_suite.py')
bootstrap=load('bootstrap',ROOT/'packaging/python/setup.py')
mf=package.mf

def config():
    return {'version':'v1.1.0-rc1','lock_digest':'b'*64,'runtime_layout':mf.MANAGED_LAYOUT,
            'entry_points':{'mt5-test':'fixture'},'supported_versions':[f'{sys.version_info.major}.{sys.version_info.minor}']}


class ManagedRuntimeTests(unittest.TestCase):
    def test_homes_and_all_directories_are_isolated(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);home=root/'home';dev=home/'Exchange/Metatrader5';dev.mkdir(parents=True)
            legacy=home/'.mtsim';legacy.mkdir()
            (dev/'marker').write_text('development');(legacy/'gui.toml').write_text('legacy')
            env={'HOME':str(home),'LOCALAPPDATA':str(root/'Local'),'XDG_DATA_HOME':str(root/'xdg'),
                 'MT5_ROOT':str(dev),'MT5_STORE':str(dev/'MarketData'),'MT5_PROJECTS':str(dev)}
            with patch.dict(os.environ,env,clear=True):
                value=config()
                expected=root/'Local/MarketForge' if sys.platform=='win32' else home/'.marketforge'
                self.assertEqual(bootstrap.cache_root(value),expected)
                selected=root/'User data ü'
                os.environ['MARKETFORGE_HOME']=str(selected)
                self.assertEqual(bootstrap.initialize_user(value),selected)
                for name in mf.USER_DIRECTORIES:self.assertTrue((selected/name).is_dir())
                for family in mf.INFERENCE_FAMILIES:self.assertTrue((selected/'Libraries/Inference'/family).is_dir())
                for name in ('Dukascopy','HistData','Inferences','Orchestrations','Benchmark'):
                    self.assertTrue((selected/name).is_dir())
                marker=selected/'Experts'/'custom.txt';marker.write_text('keep')
                bootstrap.initialize_user(value);self.assertEqual(marker.read_text(),'keep')
                self.assertEqual(bootstrap.venv_root(value),selected/'.venv'/bootstrap.key(value))
                self.assertEqual(bootstrap.pointer(value),selected/'Config/installations'/bootstrap.key(value)/'python-env.txt')
                clean=bootstrap.clean_environment(value)
                self.assertEqual(clean['MT5_ROOT'],str(selected))
                self.assertEqual(clean['MT5_STORE'],str(selected/'MarketData'))
                self.assertEqual(clean['MT5_MODELS_ROOT'],str(selected/'Models'))
                self.assertNotIn('MT5_PROJECTS',clean)
                self.assertEqual(os.environ['MT5_ROOT'],str(dev))
                self.assertEqual((legacy/'gui.toml').read_text(),'legacy')
                self.assertEqual((dev/'marker').read_text(),'development')
                os.environ['MARKETFORGE_HOME']='relative'
                with self.assertRaisesRegex(ValueError,'absolute'):bootstrap.cache_root(value)

    def test_registered_root_and_output_paths(self):
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, {}, clear=True):
            root=Path(d)/'Registered data ü'
            with patch.object(bootstrap, 'registered_data_root', return_value=str(root)):
                self.assertEqual(bootstrap.initialize_user(config()),root)
                for category,names in bootstrap.OUTPUT_DIRECTORIES.items():
                    for name in names:self.assertTrue((root/category/name).is_dir())
                env=bootstrap.clean_environment(config())
                for variable,category in [('MT5_LOGS_ROOT','Logs'),('MT5_REPORTS_ROOT','Reports'),
                                          ('MT5_OUTPUT_ROOT','Output'),('MT5_BENCHMARK_ROOT','Benchmark')]:
                    self.assertEqual(env[variable],str(root/category))
                os.environ['MARKETFORGE_HOME']=str(root/'override')
                self.assertEqual(bootstrap.cache_root(config()),root/'override')

    def test_managed_pointer_rejects_foreign_venv(self):
        with tempfile.TemporaryDirectory() as d,patch.dict(os.environ,{'MARKETFORGE_HOME':d}):
            value=config();ptr=bootstrap.pointer(value);ptr.parent.mkdir(parents=True)
            ptr.write_text(str(Path(d)/'foreign'))
            with self.assertRaisesRegex(ValueError,'escaped'):bootstrap.run(Path(d),value,'mt5-test',[])

    def test_native_paths_gate_and_legacy_prefix(self):
        self.assertEqual(mf.linux_payload_root({}),Path('/opt/marketforge'))
        self.assertEqual(mf.linux_payload_root(config()),Path('/usr/lib/marketforge'))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);package_root=root/'package';user=root/'home'
            with patch.dict(os.environ,{'MARKETFORGE_HOME':str(user)}):bootstrap.initialize_user(config())
            entries={'root':user,'config':user/'Config','experts':user/'Experts','indicators':user/'Indicators',
                     'libraries':user/'Libraries','market_data':user/'MarketData','output':user/'Output','logs':user/'Logs',
                     'bundled_experts':package_root/'bin/eas','bundled_indicators':package_root/'bin/indicators',
                     'bundled_inference':package_root/'Libraries/Inference/lightgbm'}
            for path in entries.values():path.mkdir(parents=True,exist_ok=True)
            output='\n'.join(f'{key}={value}' for key,value in entries.items())+'\ninference_backend=lightgbm\n'
            mf.verify_managed_paths(package_root,user,output)
            with self.assertRaisesRegex(ValueError,'Incorrect managed inference'):
                mf.verify_managed_paths(package_root,user,output,'pytorch')
            shutil.rmtree(user/'Logs')
            with self.assertRaisesRegex(ValueError,'Missing runtime directory'):
                mf.verify_managed_paths(package_root,user,output)

    def test_windows_launcher_uses_managed_environment_and_pointer(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);(root/'python').mkdir()
            package.launchers(root,config(),'windows')
            text=(root/'bin/mt5-test.cmd').read_text()
            self.assertIn('%MARKETFORGE_HOME%\\Config\\installations\\',text)
            self.assertIn('set "MT5_STORE=%MARKETFORGE_HOME%\\MarketData"',text)
            self.assertNotIn('Exchange/Metatrader5',text)
            self.assertIn('/v DataRoot /reg:64',text)
            gui=(root/'bin/marketforge-simulator.cmd').read_text()
            self.assertIn('/v DataRoot /reg:64',gui)
            self.assertIn('start "" "%~dp0mt5sim-gui.exe"',gui)

    @unittest.skipUnless(sys.platform=='linux' and shutil.which('dpkg-deb'),'DEB tooling required')
    def test_deb_staged_public_executables_and_relocatable_python_launcher(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);payload=root/'payload';(payload/'bin').mkdir(parents=True);(payload/'python').mkdir()
            for name in ('mt5sim-cpp','mt5sim-gui','mt5-inference-cli'):
                file=payload/'bin'/name;file.write_text('#!/bin/sh\nexit 0\n');file.chmod(0o755)
            (payload/'python/setup.py').write_text('import sys\nprint(sys.argv[2])\n')
            value=config()
            lock=mf.freeze(mf.read(ROOT/'suite.json'),'a'*40,lambda *_:'b'*40)
            package.launchers(payload,value,'linux')
            output=root/'output';(output/'dist').mkdir(parents=True)
            package.build_deb(lock,payload,output,value)
            extracted=output/'deb-inspection';private=extracted/'usr/lib/marketforge'
            self.assertFalse((extracted/'opt/marketforge').exists())
            self.assertFalse((extracted/'usr/lib/marketforge/MarketData').exists())
            self.assertFalse((output/'deb-root/DEBIAN/postinst').exists())
            self.assertIn('Terminal=true',(extracted/'usr/share/applications/marketforge-terminal.desktop').read_text())
            control=(output/'deb-root/DEBIAN/control').read_text()
            self.assertIn('Recommends: python3',control)
            self.assertNotIn('python3',next(line for line in control.splitlines() if line.startswith('Depends:')))
            for name in ('mt5sim-cpp','mt5sim-gui','mt5-inference-cli','mt5-test','marketforge-terminal'):
                path=extracted/'usr/bin'/name
                self.assertTrue(path.is_symlink())
                self.assertEqual(path.resolve(),private/'bin'/name)
            launcher=extracted/'usr/bin/mt5-test'
            # Make the current CPython available under the configured name.
            fakebin=root/'python-bin';fakebin.mkdir()
            (fakebin/('python'+value['supported_versions'][0])).symlink_to(sys.executable)
            result=subprocess.check_output([str(launcher),'--version'],text=True,
                env={**os.environ,'PATH':str(fakebin)+':'+os.environ['PATH']}).strip()
            self.assertEqual(Path(result),private)


if __name__=='__main__':unittest.main()
