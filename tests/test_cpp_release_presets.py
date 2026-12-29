"""Release preset, indicator inventory and historical-lock contracts."""
import copy
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


mf = load("marketforge")
driver = load("build_cpp_suite")
versions = load("verify_cpp_versions")


class CppReleasePresetsTests(unittest.TestCase):
    def test_compiler_cache_is_opt_in_linux_only(self):
        with patch.dict(os.environ, {"MF_USE_CCACHE": "1"}), patch.object(driver.shutil, "which", return_value="/usr/bin/ccache"):
            self.assertEqual(driver.compiler_cache_options(False), [
                "-DCMAKE_C_COMPILER_LAUNCHER=/usr/bin/ccache",
                "-DCMAKE_CXX_COMPILER_LAUNCHER=/usr/bin/ccache"])
            self.assertEqual(driver.compiler_cache_options(True), [])
        with patch.dict(os.environ, {"MF_USE_CCACHE": "0"}):
            self.assertEqual(driver.compiler_cache_options(False), [])
        with patch.dict(os.environ, {"MF_USE_CCACHE": "1"}), patch.object(driver.shutil, "which", return_value=None):
            with self.assertRaisesRegex(ValueError, "requires ccache"):
                driver.compiler_cache_options(False)

    def test_indicator_is_mandatory_in_current_manifest_but_old_locks_survive(self):
        manifest = mf.read(ROOT / "suite.json")
        locked = mf.freeze(manifest, "a"*40, lambda *_: "b"*40)
        self.assertEqual(len(locked["components"]), 10)
        self.assertEqual(mf.outputs(locked)["indicator_cpp_ref"], "b"*40)
        self.assertEqual(mf.cpp_config(locked)["sources"]["indicator"]["ref"], "b"*40)
        missing = copy.deepcopy(manifest)
        missing["components"].pop("indicator_cpp")
        with self.assertRaisesRegex(ValueError, "ten"):
            mf.validate(missing)
        missing["version"] = "v1.0.0"
        missing.pop("inference_backends", None);missing.pop("runtime_layout", None);missing["build"].pop("dukascopy_qualification_source", None);missing["build"].pop("external_runtime_source", None)
        missing["verification"] = {"upgrade_from": None}
        historic = mf.freeze(missing, "a"*40, lambda *_: "b"*40)
        self.assertEqual(len(historic["components"]), 9)
        self.assertNotIn("indicator", mf.cpp_config(historic)["sources"])
        self.assertNotIn("indicator_cpp_ref", mf.outputs(historic))

    def test_own_components_use_production_presets_and_isolated_paths(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            for windows in (False, True):
                preset = "release-windows" if windows else "release-linux"
                for name in driver.KEYS:
                    prefix = root / preset
                    args = driver.configure_command(name, root/name, root/"build"/name,
                        prefix, root/"deps", root/"installed", root/"vcpkg", root/"Qt", windows)
                    self.assertEqual(args[:3], ["cmake", "--preset", preset])
                    self.assertIn(f"-DCMAKE_INSTALL_PREFIX={prefix}", args)
                    self.assertIn("-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreadedDLL", args)
                    self.assertEqual("-DCMAKE_CXX_COMPILER=g++-14" in args, not windows)
                    self.assertIn(f"-DMARKETFORGE_BUILD_INFO={root/name/'.marketforge/build-info.json'}", args)
                for name in ("lightgbm", "sdk-consumer"):
                    args = driver.configure_command(name, root/name, root/"build"/name,
                        prefix, root/"deps", root/"installed", root/"vcpkg", root/"Qt", windows)
                    self.assertEqual(args[:3], ["cmake", "-G", "Ninja"])

    def test_explicit_pair_overrides_presets_on_both_platforms(self):
        root = Path('/example')
        for windows in (False, True):
            pair = ('selected-cc', 'selected-cxx')
            args = driver.configure_command('inference-xgboost', root, root, root,
                root, root, root, root, windows, compiler_pair=pair)
            self.assertIn('-DCMAKE_C_COMPILER=selected-cc', args)
            self.assertIn('-DCMAKE_CXX_COMPILER=selected-cxx', args)

    def test_compiler_identity_rejects_wrong_compiler_or_major(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            file = root/"CMakeFiles/3.31.6/CMakeCXXCompiler.cmake"
            file.parent.mkdir(parents=True)
            for windows, compiler, version, ok in [
                (False,"GNU","15.2.0",True), (False,"GNU","14.2.0",True), (False,"GNU","13.3.0",False),
                (False,"Clang","21.1.8",False), (True,"MSVC","19.44",True),
                (True,"Clang","21.1.8",False),
            ]:
                file.write_text(f'set(CMAKE_CXX_COMPILER "/tool/cxx")\nset(CMAKE_CXX_COMPILER_ID "{compiler}")\nset(CMAKE_CXX_COMPILER_VERSION "{version}")\n')
                if ok:
                    self.assertEqual(driver.compiler_identity(root, windows)["compiler_version"], version)
                else:
                    with self.assertRaisesRegex(ValueError, "Unexpected production compiler"):
                        driver.compiler_identity(root, windows)

    def test_staged_eas_and_indicators_are_required_and_separated(self):
        for windows in (False, True):
            with tempfile.TemporaryDirectory() as d:
                root = Path(d); prefix = root/"prefix"; runtime = root/"runtime"
                suffix = ".dll" if windows else ".so"
                for folder in ("Experts", "Indicators"):
                    (prefix/folder).mkdir(parents=True)
                    (prefix/folder/("Same Name"+suffix)).write_bytes(folder.encode())
                groups = driver.stage_programs(prefix, runtime, windows)
                self.assertEqual(groups["eas"][0].read_bytes(), b"Experts")
                self.assertEqual(groups["indicators"][0].read_bytes(), b"Indicators")
                (prefix/"Indicators"/("Same Name"+suffix)).unlink()
                with self.assertRaisesRegex(ValueError, "Missing staged Indicators"):
                    driver.stage_programs(prefix, root/"another-runtime", windows)

    def test_native_version_gate_requires_indicator_and_chart_host(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            locked = mf.freeze(mf.read(ROOT/"suite.json"), "a"*40, lambda *_: "b"*40)
            locked.pop("inference_backends", None);locked.pop("runtime_layout", None);locked["build"].pop("dukascopy_qualification_source", None);locked["build"].pop("external_runtime_source", None)
            windows = sys.platform == "win32"
            suffix = ".dll" if windows else ".so"
            folder = root/("bin" if windows else "lib")
            files = {folder/("mt5_trading_common"+suffix): "common_cpp",
                     folder/("mt5_inference"+suffix): "inference_cpp",
                     root/"bin/eas"/("Demo"+suffix): "ea_cpp",
                     root/"bin/indicators"/("RSI"+suffix): "indicator_cpp",
                     root/"bin"/("mt5sim_chart_replay_host"+suffix): "simulator_cpp"}
            for file in files:
                file.parent.mkdir(parents=True, exist_ok=True); file.touch()
            def info(path, _):
                return {"component": files[path], "version": locked["version"],
                        "commit": "b"*40, "lock_digest": mf.digest(locked)}
            response = subprocess.CompletedProcess([], 0, locked["version"]+"\n", "")
            with patch.object(versions.subprocess, "run", return_value=response), patch.object(versions, "probe_library", side_effect=info):
                self.assertEqual(len(versions.verify(root, locked)), 8)
                indicator = root/"bin/indicators"/("RSI"+suffix)
                indicator.unlink()
                with self.assertRaisesRegex(ValueError, "Missing own runtime"):
                    versions.verify(root, locked)
                indicator.touch()
                (root/"bin"/("mt5sim_chart_replay_host"+suffix)).unlink()
                with self.assertRaisesRegex(ValueError, "Missing chart"):
                    versions.verify(root, locked)

    def test_packaging_rejects_missing_indicator_version_evidence(self):
        pack = load("package_suite")
        locked = mf.freeze(mf.read(ROOT/"suite.json"), "a"*40, lambda *_: "b"*40)
        locked.pop("inference_backends", None);locked.pop("runtime_layout", None);locked["build"].pop("dukascopy_qualification_source", None);locked["build"].pop("external_runtime_source", None)
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            native = root/"native"; native.mkdir()
            components = {"bin/eas/Demo.so": "ea_cpp",
                          "bin/indicators/RSI.so": "indicator_cpp",
                          "bin/mt5sim_chart_replay_host.so": "simulator_cpp"}
            files = {path: b"module" for path in components}
            files.update({path: b"fixture" for path in ("bin/mt5sim-cpp", "bin/mt5sim-gui",
                          "bin/mt5-inference-cli", "bin/plugins/platforms/libqxcb.so")})
            files["suite.lock.json"] = json.dumps(locked).encode()
            import hashlib
            files["SHA256SUMS.json"] = json.dumps({path: hashlib.sha256(data).hexdigest()
                                                    for path, data in files.items()}).encode()
            archive = native/f'marketforge-{locked["version"]}-runtime-linux-x64-lightgbm.zip'
            with zipfile.ZipFile(archive, "w") as z:
                for path, data in files.items():
                    z.writestr(path, data)
            report = {"version": locked["version"], "lock_digest": mf.digest(locked), "success": True}
            rows = [{"file": p, "component": c, "commit": "b"*40,
                     "version": locked["version"], "lock_digest": mf.digest(locked)}
                    for p,c in components.items()]
            mf.write(native/"summary.json", report)
            mf.write(native/"marketforge-versions.json", {**report, "binaries": rows})
            pack.native_payload(locked, native, root/"ok", "linux")
            mf.write(native/"marketforge-versions.json", {**report, "binaries": [
                row for row in rows if row["component"] != "indicator_cpp"]})
            with self.assertRaisesRegex(ValueError, "native module version evidence"):
                pack.native_payload(locked, native, root/"failure", "linux")

    def test_workflow_passes_locked_indicator_through_checkout(self):
        action = (ROOT/".github/actions/prepare-suite/action.yml").read_text()
        workflow = (ROOT/".github/workflows/build-cpp.yml").read_text()
        for field in ("repository", "ref", "path"):
            self.assertIn("steps.plan.outputs.indicator_cpp_"+field, action)
            self.assertIn("steps.plan.outputs.indicator_cpp_"+field, workflow)
        self.assertIn("steps.sources.outputs.indicator_repository", workflow)
        self.assertIn("steps.sources.outputs.indicator_ref", workflow)
        self.assertIn("needs.plan.outputs.indicator_cpp_path", workflow)


if __name__ == "__main__":
    unittest.main()
