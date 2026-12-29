"""Four-backend native release layout, identity and promotion contracts."""
import copy
import os
import shutil
import importlib.util
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / (name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


mf = load("marketforge")
driver = load("build_cpp_suite")
verify = load("verify_cpp_versions")
package = load("package_suite")
release = load("release_suite")


def lock():
    return mf.freeze(mf.read(ROOT / "suite.json"), "a"*40, lambda *_: "b"*40)


def provenance(value, windows):
    records = {}
    for family, version in value["inference_backends"].items():
        row = dict(backend=family, version=version, preset=driver.production_preset(windows))
        if family in ("lightgbm", "xgboost"):
            row["commit"] = value["dependencies"]["lightgbm"]["commit"] if family == "lightgbm" else "c"*40
        else:
            row["sources"] = [{"url": "https://example.invalid/" + family, "sha256": "d"*64}]
        records[family] = row
    return records


def bundle(folder, target, value):
    mf.write(folder/"suite.lock.json", value)
    mf.write(folder/"SHA256SUMS.json", {p.relative_to(folder).as_posix(): mf.file_sha256(p)
                                      for p in folder.rglob("*") if p.is_file()})
    with zipfile.ZipFile(target, "w") as archive:
        for path in folder.rglob("*"):
            if path.is_file():
                archive.write(path, path.relative_to(folder).as_posix())


class BackendTests(unittest.TestCase):
    def test_preset_matrix_and_version_pins(self):
        value = lock()
        self.assertEqual(set(mf.cpp_config(value)["inference_backends"]), set(mf.INFERENCE_FAMILIES))
        bad = copy.deepcopy(value)
        bad["inference_backends"].pop("pytorch")
        with self.assertRaisesRegex(ValueError, "four"):
            mf.validate(bad, locked=True)
        for windows in (False, True):
            root = Path("stage")
            for family in mf.INFERENCE_FAMILIES:
                args = driver.configure_command("inference-"+family, root/"source", root/"build"/family,
                    root/"prefix", root/"deps", root/"installed", root/"vcpkg", root/"qt", windows,
                    [f"-DCMAKE_INSTALL_PREFIX={root/'prefix/inference'/family}"])
                self.assertEqual(args[:3], ["cmake", "--preset", driver.production_preset(windows)])
                self.assertIn("MarketForgeVersion.cmake", " ".join(map(str,args)))
                self.assertEqual(args[-1], f"-DCMAKE_INSTALL_PREFIX={root/'prefix/inference'/family}")

    def test_runtime_libraries_same_name_remain_independent(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            runtime = root/"runtime"
            for family in mf.INFERENCE_FAMILIES:
                native = root/"native"/family
                variant = root/"variant"/family
                (native/"bin").mkdir(parents=True)
                (variant/"bin").mkdir(parents=True)
                (native/"bin/dependency.dll").write_text(family)
                (variant/"bin/mt5_inference.dll").write_text(family)
                def resolve(command, **kwargs):
                    scan = Path(next(x.split("=", 1)[1] for x in command if str(x).startswith("-DLIBRARIES="))).parent
                    dest = Path(next(x.split("=", 1)[1] for x in command if str(x).startswith("-DDESTINATION=")))
                    (dest / "dependency.dll").write_bytes((scan / "dependency.dll").read_bytes())
                path = driver.stage_inference(runtime, native, variant, family, True, resolve)
                self.assertEqual(path.read_text(), family)
            for family, path in mf.inference_paths(runtime, lock(), True).items():
                self.assertEqual(path.read_text(), family)
                self.assertEqual((path.parent/"dependency.dll").read_text(), family)
                env = mf.inference_environment({"PATH":"system"}, path, True)
                self.assertEqual(env["PATH"], str(path.parent)+";system")
            self.assertFalse((runtime/"bin/mt5_inference.dll").exists())

    def test_native_torch_excludes_python_bindings(self):
        for windows in (False, True):
            with self.subTest(windows=windows), tempfile.TemporaryDirectory() as d:
                root = Path(d)
                folder = "bin" if windows else "lib"
                native = root / "native"
                variant = root / "variant"
                (native / folder).mkdir(parents=True)
                (variant / folder).mkdir(parents=True)
                runtime = root / "runtime"
                target = mf.inference_paths(runtime, {"inference_backends": {}}, windows)["pytorch"]
                (variant / folder / target.name).touch()
                names = ("torch.dll", "torch_python.dll") if windows else ("libtorch.so", "libtorch_python.so.2")
                for name in names:
                    (native / folder / name).touch()
                commands = []
                def run(command, **kwargs):
                    commands.append(command)
                    if command[0] == "cmake":
                        scan = Path(next(x.split("=", 1)[1] for x in command if str(x).startswith("-DLIBRARIES="))).parent
                        dest = Path(next(x.split("=", 1)[1] for x in command if str(x).startswith("-DDESTINATION=")))
                        self.assertTrue((scan / names[1]).exists())
                        (dest / names[0]).write_bytes((scan / names[0]).read_bytes())
                    return ""
                driver.stage_inference(runtime, native, variant, "pytorch", windows, run)
                self.assertTrue((target.parent / names[0]).exists())
                self.assertFalse((target.parent / names[1]).exists())
                self.assertNotIn(names[1], str(commands))

    @unittest.skipUnless(sys.platform == "linux" and all(shutil.which(x) for x in ("cc", "cmake", "ldd")),
                         "ELF dependency resolver required")
    def test_real_elf_closure_ignores_unused_broken_sdk_library(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            native, variant, runtime = (root / name for name in ("native", "variant", "runtime"))
            (native / "lib").mkdir(parents=True)
            (variant / "lib").mkdir(parents=True)
            def compile_library(name, text, directory, dependencies=()):
                source = root / (name + ".c")
                source.write_text(text)
                subprocess.run(["cc", "-shared", "-fPIC", str(source), "-Wl,-rpath,$ORIGIN",
                    "-Wl,-soname," + name, "-L" + str(native / "lib"),
                    *["-l:" + dep for dep in dependencies], "-o", str(directory / name)], check=True)
            compile_library("libleaf.so", "int leaf(void){return 42;}", native / "lib")
            compile_library("libmiddle.so", "extern int leaf(void); int middle(void){return leaf();}",
                            native / "lib", ("libleaf.so",))
            compile_library("libtorch_python.so", "int python(void){return 1;}", native / "lib")
            compile_library("libunused_test.so", "extern int python(void); int test(void){return python();}",
                            native / "lib", ("libtorch_python.so",))
            compile_library("libmt5_inference.so", "extern int middle(void); int inference(void){return middle();}",
                            variant / "lib", ("libmiddle.so",))
            (native / "lib/libtorch_python.so").unlink()
            def run(command, **kwargs):
                # Fixtures already have $ORIGIN; exercise real CMake and ldd
                # even on development hosts without patchelf.
                if command[0] == "patchelf" and not shutil.which("patchelf"):
                    return ""
                result = subprocess.run(list(map(str, command)), env=kwargs.get("env", os.environ),
                                        capture_output=True, text=True, check=True)
                return result.stdout
            target = driver.stage_inference(runtime, native, variant, "pytorch", False, run)
            self.assertEqual({p.name for p in target.parent.iterdir()},
                             {"libmt5_inference.so", "libmiddle.so", "libleaf.so"})
            # A real dependency on Python is not silently suppressed.
            compile_library("libtorch_python.so", "int python(void){return 1;}", native / "lib")
            compile_library("libmt5_inference.so", "extern int python(void); int inference(void){return python();}",
                            variant / "lib", ("libtorch_python.so",))
            with self.assertRaisesRegex(ValueError, "depends on Python bindings"):
                driver.stage_inference(root / "rejected", native, variant, "pytorch", False, run)
            shutil.rmtree(native)
            shutil.rmtree(variant)
            driver.check_linux_linkage(target, run)

    def test_provenance_becomes_immutable_rc_baseline(self):
        value = lock()
        value["python_dependencies"] = {cell:{name:mf.versions(value["version"])["python"] for name in release.OWN_PYTHON}
                                         for cell in release.expected_cells(value)}
        with self.assertRaisesRegex(ValueError, "native backend provenance"):
            release.stable_manifest(value, "suite.json")
        value["native_backend_provenance"] = {"linux": provenance(value, False), "windows":provenance(value, True)}
        stable = release.stable_manifest(value, "suite.json")
        self.assertEqual(stable["native_backend_provenance"], value["native_backend_provenance"])
        bad = copy.deepcopy(stable)
        bad["native_backend_provenance"]["linux"]["pytorch"]["sources"][0]["sha256"] = "bad"
        with self.assertRaisesRegex(ValueError, "vendor source digest"):
            mf.validate(bad)

    def test_family_detection_rejects_mislabeled_or_duplicate_report(self):
        for family in mf.INFERENCE_FAMILIES:
            mf.verify_inference_info("Inference ABI : 1\nModel family : "+family.upper()+"\n", family)
        for info in ("lightgbm", "Model family: XGBOOST", "Model family: LIGHTGBM\nModel family: LIGHTGBM"):
            with self.assertRaises(ValueError):
                mf.verify_inference_info(info, "lightgbm")
        value = lock()
        rows = [dict(file=p.as_posix(), component="inference_cpp", backend=f,
                     commit="b"*40, version=value["version"], lock_digest=mf.digest(value))
                for f,p in mf.inference_paths(Path(),value,False).items()]
        mf.verify_backend_rows(value, {"binaries":rows}, False)
        for bad in (rows[:-1], rows+[rows[0]], [{**rows[0], "backend":"xgboost"}, *rows[1:]]):
            with self.assertRaises(ValueError):
                mf.verify_backend_rows(value, {"binaries":bad}, False)

    def test_version_probe_checks_actual_library_family(self):
        value = lock()
        windows = sys.platform == "win32"
        suffix = ".dll" if windows else ".so"
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            paths = mf.inference_paths(root, value, windows)
            components = {p:"inference_cpp" for p in paths.values()}
            components.update({root/("bin" if windows else "lib")/("mt5_trading_common"+suffix):"common_cpp",
                               root/"bin/eas"/("demo"+suffix):"ea_cpp",
                               root/"bin/indicators"/("RSI"+suffix):"indicator_cpp",
                               root/"bin"/("mt5sim_chart_replay_host"+suffix):"simulator_cpp"})
            for path in components:
                path.parent.mkdir(parents=True,exist_ok=True)
                path.touch()
            def metadata(path, _, *, timeout=30):
                return dict(component=components[path], commit="b"*40,
                            version=value["version"], lock_digest=mf.digest(value))
            def execute(args, **kwargs):
                if "--info" in args:
                    family = Path(args[2]).parent.name
                    return subprocess.CompletedProcess(args,0,"Model family : "+family.upper()+"\n","")
                return subprocess.CompletedProcess(args,0,value["version"]+"\n","")
            with patch.object(verify,"probe_library",side_effect=metadata), patch.object(verify.subprocess,"run",side_effect=execute):
                rows = verify.verify(root,value)
                mf.verify_backend_rows(value,{"binaries":rows},windows)
                paths["catboost"].unlink()
                with self.assertRaisesRegex(ValueError, "Missing inference backend: catboost"):
                    verify.verify(root,value)

    def test_runtime_packaging_rejects_missing_family_and_mt5_mismatch(self):
        value = lock()
        for windows in (False,True):
            platform = "windows" if windows else "linux"
            suffix = ".dll" if windows else ".so"
            exe = ".exe" if windows else ""
            with tempfile.TemporaryDirectory() as d:
                root = Path(d)
                runtime = root/"runtime"; native = root/"native"; native.mkdir()
                paths = mf.inference_paths(runtime,value,windows)
                components = {p:"inference_cpp" for p in paths.values()}
                components.update({runtime/"bin/eas"/("demo"+suffix):"ea_cpp",
                                   runtime/"bin/indicators"/("RSI"+suffix):"indicator_cpp",
                                   runtime/"bin"/("mt5sim_chart_replay_host"+suffix):"simulator_cpp"})
                rows = []
                for p,component in components.items():
                    p.parent.mkdir(parents=True,exist_ok=True)
                    p.write_text(p.parent.name)
                    row = dict(file=p.relative_to(runtime).as_posix(), component=component,
                               commit="b"*40, version=value["version"],lock_digest=mf.digest(value))
                    if component=="inference_cpp":row["backend"]=p.parent.name
                    rows.append(row)
                for name in ("mt5sim-cpp","mt5sim-gui","mt5-inference-cli"):
                    (runtime/"bin"/(name+exe)).touch()
                qt = runtime/"bin/plugins/platforms"/("qwindows.dll" if windows else "libqxcb.so")
                qt.parent.mkdir(parents=True);qt.touch()
                if windows:
                    import struct
                    pe=bytearray(158);pe[:2]=b'MZ';struct.pack_into('<I',pe,60,64)
                    pe[64:68]=b'PE\0\0';struct.pack_into('<H',pe,88,0x20b)
                    struct.pack_into('<H',pe,156,2)
                    (runtime/'bin/mt5sim-gui.exe').write_bytes(pe)
                    style=runtime/'bin/plugins/styles/qmodernwindowsstyle.dll'
                    style.parent.mkdir();style.touch()
                records = provenance(value,windows)
                mf.write(runtime/"native-backend-provenance.json",records)
                (runtime/"marketforge-runtime.layout").write_text(mf.RUNTIME_MARKER+"\n")
                mf.write(native/"summary.json",dict(success=True,native_backend_provenance=records))
                report = dict(version=value["version"],lock_digest=mf.digest(value),binaries=rows)
                mf.write(native/"marketforge-versions.json",report)
                bundle(runtime,native/f'marketforge-{value["version"]}-runtime-{platform}-x64-all-backends.zip',value)
                def write_mt5(family, wrong=False):
                    integration=root/("mt5-"+family)
                    target=integration/"MQL5/Libraries"/paths[family].name
                    target.parent.mkdir(parents=True,exist_ok=True)
                    target.write_bytes(b"wrong" if wrong else paths[family].read_bytes())
                    mf.write(integration/"native-backend-provenance.json",records[family])
                    (integration/"SHA256SUMS.json").unlink(missing_ok=True)
                    bundle(integration,native/f'marketforge-{value["version"]}-mt5-windows-x64-{family}.zip',value)
                if windows:
                    for family in paths:write_mt5(family)
                package.native_payload(value,native,root/"ok",platform)
                mf.write(native/"marketforge-versions.json",{**report,"binaries":[r for r in rows if r.get("backend")!="pytorch"]})
                with self.assertRaisesRegex(ValueError,"inference backend evidence"):
                    package.native_payload(value,native,root/"bad",platform)
                if windows:
                    mf.write(native/"marketforge-versions.json",report)
                    write_mt5("pytorch",wrong=True)
                    with self.assertRaisesRegex(ValueError,"closure differs: pytorch"):
                        package.native_payload(value,native,root/"wrong",platform)


if __name__ == "__main__":
    unittest.main()
