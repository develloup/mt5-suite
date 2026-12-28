"""Developer SDK staging, installation isolation and verification contracts."""
import importlib.util
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT=Path(__file__).resolve().parents[1]
def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
    return module
sdk=load('sdk_release',ROOT/'tools/sdk_release.py')
mf=load('marketforge',ROOT/'tools/marketforge.py')

def put(root,name,content=b'fixture'):
    path=root/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(content)
    return path

class SDKTests(unittest.TestCase):
    def lock(self):return mf.freeze(mf.read(ROOT/'suite.json'),'a'*40,lambda *_:'b'*40)

    def test_example_programs_enable_public_dll_export(self):
        cmake = (ROOT/'packaging/sdk/examples/CMakeLists.txt').read_text()
        loop = cmake.split('foreach(program example_ea example_indicator example_inference_ea)', 1)[1].split('endforeach()', 1)[0]
        self.assertIn('add_library(${program} MODULE ${program}.cpp)', loop)
        self.assertIn('target_compile_definitions(${program} PRIVATE MT5SIM_BUILDING_PROGRAM=1)', loop)

    def test_stage_uses_installed_exports_and_separate_inference_closures(self):
        for windows in (False,True):
            with self.subTest(windows=windows),tempfile.TemporaryDirectory() as d:
                root=Path(d);prefix=root/'prefix';dep=root/'deps';runtime=root/'runtime';target=root/'sdk'
                for name in ('include/mt5sim/program_api.h','include/mt5trading/common/project_paths.hpp',
                    'lib/cmake/MT5Sim/MT5SimConfig.cmake','lib/cmake/MT5TradingCommon/MT5TradingCommonConfig.cmake',
                    'lib/'+('mt5sim_sdk_network.lib' if windows else 'libmt5sim_sdk_network.a')):
                    put(prefix,name)
                if windows:put(prefix,'lib/mt5_trading_common.lib')
                put(prefix,'native/pytorch/vendor-huge-file')
                put(runtime,'bin/mt5_trading_common.dll' if windows else 'lib/libmt5_trading_common.so')
                put(runtime,'licenses/NOTICE')
                put(dep,'include/sqlite3.h');put(dep,'debug/lib/unused')
                variants={}
                for family in sdk.FAMILIES:
                    variant=prefix/'inference'/family;variants[family]=variant
                    put(variant,'include/mt5/inference/runtime_api.h')
                    put(variant,'lib/cmake/mt5-inference/mt5-inference-config.cmake')
                    if windows:put(variant,'lib/mt5_inference.lib')
                    lib='mt5_inference.dll' if windows else 'libmt5_inference.so'
                    put(runtime,'Libraries/Inference/'+family+'/'+lib,family.encode())
                lock=self.lock()
                sdk.stage(prefix,dep,runtime,variants,target,lock,
                          {'compiler_id':'MSVC' if windows else 'GNU','compiler_version':'19.44' if windows else '15.2'},mf,
                          lambda args:self.fail('No fixture ELF should be patched'),windows)
                self.assertEqual(mf.read(target/'marketforge-sdk.json')['lock_digest'],mf.digest(lock))
                self.assertEqual((target/'README.md').read_bytes(),
                                 (ROOT/'maintenance/sdk.md').read_bytes())
                self.assertFalse((target/'native').exists());self.assertFalse((target/'dependencies/debug').exists())
                for family in sdk.FAMILIES:
                    installed=target/'inference'/family/('bin' if windows else 'lib')/lib
                    self.assertEqual(installed.read_bytes(),family.encode())
                installed.unlink()
                with self.assertRaisesRegex(ValueError,'Missing developer SDK file'):sdk.validate_layout(target,windows)

    @unittest.skipUnless(sys.platform=='linux','Linux SDK installation script')
    def test_install_destdir_header_alias_and_no_overwrite(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/'SDK source';stage=root/'staged';source.mkdir()
            shutil.copy2(ROOT/'packaging/sdk/install-sdk.sh',source/'install-sdk.sh')
            put(source,'VERSION',b'v1.1.0-rc1\n');put(source,'include/mt5sim/program_api.h')
            env={**os.environ,'DESTDIR':str(stage)}
            args=['sh',str(source/'install-sdk.sh'),'--prefix','/usr/local']
            subprocess.run(args,env=env,check=True)
            private=stage/'usr/local/lib/marketforge/sdk/v1.1.0-rc1'
            public=stage/'usr/local/include/marketforge/v1.1.0-rc1'
            self.assertTrue(public.is_symlink())
            self.assertEqual(public.resolve(),private/'include')
            self.assertTrue((public/'mt5sim/program_api.h').is_file())
            (private/'keep').write_text('keep')
            self.assertNotEqual(subprocess.run(args,env=env).returncode,0)
            self.assertEqual((private/'keep').read_text(),'keep')

    def test_release_gate_requires_every_family_and_correct_archive_hash(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);lock=self.lock()
            archive=put(root,f"marketforge-{lock['version']}-sdk-linux-x64-all-backends.zip")
            evidence={f:{"examples":True,"host_replay":True} for f in sdk.FAMILIES}
            summary={"sdk_verification":evidence,"sdk_archive_sha256":mf.file_sha256(archive)}
            mf.verify_sdk_evidence(lock,root,summary,'linux')
            evidence.pop('pytorch')
            with self.assertRaisesRegex(ValueError,'Missing relocated SDK verification'):
                mf.verify_sdk_evidence(lock,root,summary,'linux')
            evidence['pytorch']={"examples":True,"host_replay":True}
            archive.write_bytes(b'changed')
            with self.assertRaisesRegex(ValueError,'invalid developer SDK archive'):
                mf.verify_sdk_evidence(lock,root,summary,'linux')

    def test_verification_runs_all_families_from_relocated_source(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);runtime=root/'runtime';installed=root/'SDK relocated';work=root/'tests'
            shutil.copytree(ROOT/'packaging/sdk/examples',installed/'examples')
            calls=[]
            def run(args,**kwargs):
                args=list(map(str,args));calls.append((args,kwargs))
                if 'run' in args:
                    report=Path(args[args.index('--output-dir')+1]);mf.write(report/'report.json',{'status':'completed'})
            result=sdk.verify(installed,work,runtime,root/'fixture',root/'market',run,{},False,mf)
            self.assertEqual(set(result),set(sdk.FAMILIES))
            for family in sdk.FAMILIES:
                configure=next((args,kw) for args,kw in calls if '-DMARKETFORGE_INFERENCE_BACKEND='+family in args)
                self.assertEqual(configure[1]['env']['MARKETFORGE_SDK_ROOT'],str(installed))
                self.assertNotIn('CMAKE_TOOLCHAIN_FILE',configure[1]['env'])
                host=next((args,kw) for args,kw in calls if 'run' in args and kw['env'].get('MARKETFORGE_INFERENCE_BACKEND')==family)
                self.assertNotIn('--library-path',host[0])
            self.assertEqual(len([args for args,_ in calls if args[0]=='ctest']),4)

if __name__=='__main__':unittest.main()
