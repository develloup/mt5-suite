"""Mandatory SDK packaging and Windows developer launcher contracts."""
import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch
from component_metadata_fixture import workspace_loader

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('package_suite',ROOT/'tools/package_suite.py')
pack=importlib.util.module_from_spec(spec);spec.loader.exec_module(pack)
mf=pack.mf

class InstalledSDKTests(unittest.TestCase):
    def test_sdk_archive_is_required_and_verified(self):
        lock=mf.freeze(mf.read(ROOT/'suite.json'),'a'*40,lambda *_:'b'*40,
                       workspace_loader=workspace_loader(mf))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);native=root/'native';native.mkdir();payload=root/'payload'
            with self.assertRaisesRegex(ValueError,'Missing unique developer SDK'):
                pack.stage_sdk(lock,native,payload,'windows')
            source=root/'source';source.mkdir()
            mf.write(source/'suite.lock.json',lock)
            mf.write(source/'marketforge-sdk.json',{'version':lock['version'],'lock_digest':mf.digest(lock),
                'platform':'windows','configuration':'Release','families':list(mf.INFERENCE_FAMILIES),
                'workspace_paths':{key:mf.workspace.name(lock,key) for key in ('experts','indicators','libraries')}})
            (source/'examples').mkdir();(source/'examples/test.cpp').write_text('fixture')
            (source/'Developer-Terminal.cmd').write_text('standalone')
            mf.write(source/'SHA256SUMS.json',mf.payload_inventory(source))
            archive=Path(shutil.make_archive(str(native/f"marketforge-{lock['version']}-sdk-windows-x64-all-backends"),'zip',source))
            summary={'sdk_verification':{f:{'examples':True,'host_replay':True} for f in mf.INFERENCE_FAMILIES},
                     'sdk_archive_sha256':pack.sha(archive)}
            mf.write(native/'summary.json',summary)
            # Missing real SDK exports must fail even with a valid archive hash.
            with self.assertRaisesRegex(ValueError,'Missing developer SDK file'):
                pack.stage_sdk(lock,native,payload,'windows')
            shutil.rmtree(payload)
            archive.write_bytes(b'corrupted')
            with self.assertRaisesRegex(ValueError,'invalid developer SDK archive'):
                pack.stage_sdk(lock,native,payload,'windows')

    def test_complete_sdk_staging_preserves_archive_and_relocates_modules(self):
        lock=mf.freeze(mf.read(ROOT/'suite.json'),'a'*40,lambda *_:'b'*40,
                       workspace_loader=workspace_loader(mf))
        with tempfile.TemporaryDirectory() as d:
            root=Path(d); native=root/'native'; native.mkdir()
            payload=root/'payload'; source=root/'source'; source.mkdir()
            files=['bin/mt5_trading_common.dll','lib/mt5_trading_common.lib',
                   'include/mt5sim/program_api.h','include/mt5trading/common/project_paths.hpp',
                   'include/mt5trading/common/managed_paths.hpp',
                   'lib/cmake/MT5Sim/MT5SimConfig.cmake',
                   'lib/cmake/MT5TradingCommon/MT5TradingCommonConfig.cmake',
                   'cmake/MarketForgeSDK.cmake','examples/CMakePresets.json',
                   'lib/mt5sim_sdk_network.lib','Developer-Terminal.cmd']
            for family in mf.INFERENCE_FAMILIES:
                files.extend(f'inference/{family}/{name}' for name in (
                    'include/mt5/inference/runtime_api.h',
                    'lib/cmake/mt5-inference/mt5-inference-config.cmake',
                    'bin/mt5_inference.dll','lib/mt5_inference.lib'))
                files.append(f'example-sources/Inferences/{family}/demo.cpp')
            for folder,native_dir in [('Experts','eas'),('Indicators','indicators')]:
                files.append(f'example-sources/{folder}/demo.cpp')
                module=payload/'bin'/native_dir/'demo.dll'
                module.parent.mkdir(parents=True); module.write_bytes(folder.encode())
            for name in files:
                path=source/name; path.parent.mkdir(parents=True,exist_ok=True)
                path.write_text(name,encoding='utf-8')
            mf.write(source/'suite.lock.json',lock)
            mf.write(source/'marketforge-sdk.json',{'version':lock['version'],
                'lock_digest':mf.digest(lock),'platform':'windows',
                'configuration':'Release','families':list(mf.INFERENCE_FAMILIES),
                'workspace_paths':{key:mf.workspace.name(lock,key) for key in ('experts','indicators','libraries')}})
            mf.write(source/'SHA256SUMS.json',mf.payload_inventory(source))
            archive=Path(shutil.make_archive(str(native/f"marketforge-{lock['version']}-sdk-windows-x64-all-backends"),'zip',source))
            original=pack.sha(archive)
            mf.write(native/'summary.json',{'sdk_verification':{f:{'examples':True,'host_replay':True}
                for f in mf.INFERENCE_FAMILIES},'sdk_archive_sha256':original})
            pack.stage_sdk(lock,native,payload,'windows')
            sdk=payload/'sdk'; examples=root/'example-data'
            self.assertEqual(pack.sha(archive),original)
            inventory=mf.payload_inventory(sdk)
            inventory.pop('SHA256SUMS.json')
            self.assertEqual(mf.read(sdk/'SHA256SUMS.json'),inventory)
            for name in ('examples','example-sources','Developer-Terminal.cmd'):
                self.assertFalse((sdk/name).exists())
            for folder,native_dir in [('Experts','eas'),('Indicators','indicators')]:
                self.assertFalse((payload/'bin'/native_dir).exists())
                self.assertEqual((examples/folder/'demo.dll').read_bytes(),folder.encode())
                self.assertTrue((examples/folder/'demo.cpp').is_file())
            for family in mf.INFERENCE_FAMILIES:
                self.assertTrue((examples/'Inferences'/family/'demo.cpp').is_file())
                self.assertTrue((sdk/'inference'/family/'bin/mt5_inference.dll').is_file())

    def test_windows_developer_launcher_and_shortcuts(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d)
            config={'runtime_layout':mf.MANAGED_LAYOUT,'version':'v1.1.0-rc17','lock_digest':'a'*64,'entry_points':{}}
            pack.launchers(root,config,'windows')
            launcher=(root/'bin/marketforge-developer-terminal.cmd').read_text()
            self.assertIn('-Mode Terminal -Developer',launcher)
            init=(root/'bin/marketforge-developer-init.cmd').read_text()
            self.assertIn('vswhere.exe',init)
            self.assertIn('-products *',init)
            self.assertIn('-arch=x64 -host_arch=x64',init)
            self.assertIn('set "MF_SELECTED_VENV=%VIRTUAL_ENV%"',init)
            self.assertIn('set "VIRTUAL_ENV=%MF_SELECTED_VENV%"',init)
            self.assertEqual(init.count('call :restore_marketforge_path'),2)
            self.assertNotIn('setx ',init.lower())
            self.assertIn('Restart this terminal',init)
            installer=(ROOT/'packaging/windows/installer.nsi').read_text()
            self.assertIn('MarketForge Developer Terminal.lnk',installer)
            self.assertIn('SDK Dokumentation.lnk',installer)
            self.assertIn('Delete "$DESKTOP\\MarketForge ${MF_VERSION} Developer Terminal.lnk"',installer)

if __name__=='__main__':unittest.main()

class ExampleRelocationTests(unittest.TestCase):
    def test_optional_modules_are_not_in_program_payload(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);payload=root/'payload';examples=root/'example-data'
            for folder,native in [('Experts','eas'),('Indicators','indicators')]:
                source=payload/'bin'/native;source.mkdir(parents=True)
                (source/'demo.dll').write_bytes(folder.encode())
                target=examples/folder;target.mkdir(parents=True)
                (target/'demo.cpp').write_text('source')
            pack.relocate_example_modules(payload,examples)
            for folder,native in [('Experts','eas'),('Indicators','indicators')]:
                self.assertFalse((payload/'bin'/native).exists())
                self.assertEqual((examples/folder/'demo.dll').read_bytes(),folder.encode())
                self.assertTrue((examples/folder/'demo.cpp').is_file())
