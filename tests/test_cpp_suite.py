from contextlib import closing, redirect_stdout
import importlib.util
import io
import json
import os
from pathlib import Path
import shutil
import sqlite3
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).parents[1]

def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

driver = load("build_cpp_suite")
fixture = load("cpp_integration_fixture")


class CppWorkflowTests(unittest.TestCase):
    def test_relocated_ea_paths_cover_every_backend_and_preserve_module(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            for windows in (False, True):
                with self.subTest(windows=windows):
                    runtime = root / ("windows" if windows else "linux")
                    source = runtime / "bin/eas" / ("model_inference_ea.dll" if windows else "model_inference_ea.so")
                    source.parent.mkdir(parents=True)
                    source.write_bytes(b"EA module")
                    calls = []
                    def run(command, **kwargs):
                        module = command[-1]
                        self.assertEqual(module.read_bytes(), source.read_bytes())
                        self.assertEqual(command[1:3], ["ea", "check"])
                        self.assertEqual(Path(kwargs["env"]["MARKETFORGE_HOME"]), module.parent.parent)
                        self.assertTrue(kwargs["capture"])
                        calls.append((module.parent.parent.parent.name, kwargs["env"]["MARKETFORGE_INFERENCE_BACKEND"]))
                        return f"EA OK\nPath: {module}\n"
                    # Windows CI pipes stdout through CP1252, even though
                    # filesystem paths and child-process output are Unicode.
                    for encoding in ("cp1252", "utf-8"):
                        calls.clear()
                        with io.TextIOWrapper(io.BytesIO(), encoding=encoding, errors="strict") as stdout:
                            with redirect_stdout(stdout):
                                driver.verify_relocated_ea_paths(runtime, runtime / "out", {}, root, windows, run)
                            stdout.flush()
                            log = stdout.buffer.getvalue().decode(encoding)
                        self.assertIn("User data ü", log)
                        self.assertIn(r"User data \u65e5\u672c" if encoding == "cp1252" else "User data 日本", log)
                        self.assertCountEqual(calls, [(label, family) for label in ("User data ü", "User data 日本")
                                                      for family in driver.mf.INFERENCE_FAMILIES])
                    self.assertEqual(source.read_bytes(), b"EA module")
                    with self.assertRaisesRegex(ValueError, "lost success or Unicode path"):
                        driver.verify_relocated_ea_paths(runtime, runtime / "out", {}, root, windows,
                                                         lambda *args, **kwargs: "EA OK")

    def test_native_notices_independent_of_binary_closure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            sdk, runtime = root / "sdk", root / "runtime"
            sdk.mkdir()
            (sdk / "LICENSE").touch()
            with self.assertRaisesRegex(ValueError, "Missing redistribution notices"):
                driver.stage_native_notices(runtime, sdk, "pytorch")
            (sdk / "LICENSE").write_text("upstream")
            (sdk / "licenses").mkdir()
            (sdk / "licenses/dependency.txt").write_text("third party")
            (sdk / "unused.so").write_bytes(b"binary")
            driver.stage_native_notices(runtime, sdk, "pytorch")
            dest = runtime / "licenses/pytorch"
            self.assertEqual((dest / "LICENSE").read_text(), "upstream")
            self.assertEqual((dest / "licenses/dependency.txt").read_text(), "third party")
            self.assertFalse((dest / "unused.so").exists())

    def test_failed_command_retains_timing_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            value = driver.config()

            def execute(command, **kwargs):
                if command == ["cmake", "--version"]:
                    return subprocess.CompletedProcess(command, 42)
                self.assertEqual(command, ["git", "rev-parse", "HEAD"])
                name = Path(kwargs["cwd"]).name
                sha = value["dependencies"].get(name, value["sources"].get(name, {}).get("ref"))
                return subprocess.CompletedProcess(command, 0, stdout=sha + "\n")

            (root / "cpp").mkdir()
            shutil.copy2(ROOT / "cpp/vcpkg.json", root / "cpp/vcpkg.json")
            driver.mf.write(root / ".marketforge/lock.json", driver.mf.freeze(driver.mf.read(ROOT / "suite.json"), "a"*40, lambda *_: "b"*40))
            with patch.object(driver, "ROOT", root), patch.object(driver, "config", return_value=value), \
                    patch.object(driver.shutil, "which", side_effect=lambda name: str(root / name)), \
                    patch.object(driver.subprocess, "run", side_effect=execute):
                with self.assertRaisesRegex(RuntimeError, "Command failed [(]42[)]"):
                    driver.build()
            timings = json.loads((root / "cpp-validation/reports/command-timings.json").read_text())
            self.assertEqual(len(timings), len(driver.KEYS) + 3)
            self.assertEqual(timings[-1]["returncode"], 42)
            self.assertTrue(all(row["seconds"] >= 0 for row in timings))

    def test_missing_compiler_retains_failure_summary(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            driver.mf.write(root / ".marketforge/lock.json", driver.mf.freeze(
                driver.mf.read(ROOT / "suite.json"), "a"*40, lambda *_: "b"*40))
            with patch.object(driver, "ROOT", root), patch.object(driver, "config", return_value=driver.config()), \
                    patch.object(driver.shutil, "which", side_effect=["/mock/cc", None]), \
                    patch.object(driver.subprocess, "run") as run, \
                    patch.dict(os.environ, {"MF_USE_CCACHE": "0"}):
                with self.assertRaisesRegex(ValueError, "Production compiler pair unavailable"):
                    driver.build()
                run.assert_not_called()
            summary = json.loads((root / "cpp-validation/reports/summary.json").read_text())
            self.assertFalse(summary["success"])
            self.assertIn("Production compiler pair unavailable", summary["error"])

    @unittest.skipUnless(sys.platform == "linux" and all(shutil.which(tool) for tool in
                         ("cc", "cmake", "patchelf")), "Linux native packaging tools required")
    def test_linux_package_avoids_system_library_collision(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            runtime, deps, stage = (root / name for name in ("runtime", "deps", "scan"))
            (runtime / "bin").mkdir(parents=True)
            (runtime / "lib").mkdir()
            deps.mkdir()
            clean = os.environ.copy()
            clean.pop("LD_LIBRARY_PATH", None)
            clean.pop("LD_PRELOAD", None)

            def run(command):
                result = subprocess.run(list(map(str, command)), env=clean,
                                        capture_output=True, text=True)
                if result.returncode:
                    self.fail(f"{command}: {result.stdout}\n{result.stderr}")
                return result

            def compile_c(name, code, args):
                source = root / (name + ".c")
                source.write_text(code, encoding="utf-8")
                run(["cc", source, *args])

            # Same SONAME as Ubuntu's zlib, but a private test-only symbol.
            leaf = deps / "libz.so.1"
            compile_c("leaf", "int suite_value(void){return 42;}",
                      ["-shared", "-fPIC", "-Wl,-soname,libz.so.1", "-o", leaf])
            roots = []
            for name, rpath in (("a", str(deps)), ("b", "")):
                library = runtime / "lib" / ("lib" + name + ".so")
                compile_c(name, f"extern int suite_value(void); int {name}(void){{return suite_value();}}",
                          ["-shared", "-fPIC", "-Wl,-soname,lib" + name + ".so",
                           "-L" + str(deps), "-l:libz.so.1", *(["-Wl,-rpath," + rpath] if rpath else []),
                           "-o", library])
                roots.append(library)
            program = runtime / "bin/check"
            compile_c("main", "extern int a(void),b(void); int main(void){return a()+b()!=84;}",
                      [*roots, leaf, "-Wl,-rpath,$ORIGIN/../lib", "-o", program])
            before = {p: p.read_bytes() for p in [*roots, program, leaf]}
            script = ROOT / "tools/package_cpp_runtime.cmake"
            old = subprocess.run(["cmake", "-DLIBRARIES=" + ";".join(map(str, roots)),
                                  "-DSEARCH_DIRS=" + str(deps), "-DDESTINATION=" + str(root / "old"),
                                  "-P", str(script)], env=clean, capture_output=True, text=True)
            self.assertNotEqual(old.returncode, 0)
            self.assertIn("Multiple conflicting paths", old.stderr)
            driver.prepare_linux_runtime(runtime, deps, stage, run)
            self.assertTrue(all(p.read_bytes() == data for p, data in before.items()))
            run(["cmake", "-DEXECUTABLES=" + str(stage / "bin/check"),
                 "-DLIBRARIES=" + ";".join(str(stage / p.relative_to(runtime)) for p in roots),
                 "-DSEARCH_DIRS=" + str(stage / "lib"),
                 "-DDESTINATION=" + str(runtime / "lib"), "-P", script])
            for path in [program, *runtime.glob("lib/*.so*")]:
                run(["patchelf", "--set-rpath", "$ORIGIN:$ORIGIN/../lib:$ORIGIN/../../lib", path])
            shutil.rmtree(stage)
            shutil.rmtree(deps)
            relocated = root / "relocated"
            runtime.rename(relocated)
            run([relocated / "bin/check"])

    @unittest.skipUnless(sys.platform == 'linux' and all(shutil.which(x) for x in ('cc','cmake','patchelf')),
                         'Linux native packaging tools required')
    def test_system_transitive_dependency_uses_staged_soname_after_relocation(self):
        zlib=Path('/usr/lib/x86_64-linux-gnu/libz.so.1')
        if not zlib.exists():self.skipTest('System zlib fixture unavailable')
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);runtime=root/'runtime';deps=root/'deps';stage=root/'scan';external=root/'system-like'
            (runtime/'bin').mkdir(parents=True);(runtime/'lib').mkdir();deps.mkdir();external.mkdir()
            clean=os.environ.copy();clean.pop('LD_LIBRARY_PATH',None);clean.pop('LD_PRELOAD',None)
            def run(args):
                result=subprocess.run(list(map(str,args)),env=clean,capture_output=True,text=True)
                if result.returncode:self.fail(result.stdout+'\n'+result.stderr)
                return result
            shutil.copy2(zlib,deps/'libz.so.1')
            source=root/'a.c';source.write_text('extern const char* zlibVersion(void); int a(void){return zlibVersion()[0]==49;}')
            run(['cc','-shared','-fPIC',source,'-Wl,-soname,liba.so','-L'+str(deps),'-l:libz.so.1','-o',runtime/'lib/liba.so'])
            # An unpatched system library reached by a plugin: it resolves zlib
            # through the system, independently of the staged producer roots.
            source=root/'b.c';source.write_text('extern const char* zlibVersion(void); int b(void){return zlibVersion()[0]==49;}')
            run(['cc','-shared','-fPIC',source,'-Wl,-soname,libb.so',zlib,'-o',external/'libb.so'])
            source=root/'main.c';source.write_text('extern int a(void),b(void); int main(void){return a()+b()!=2;}')
            run(['cc',source,runtime/'lib/liba.so',external/'libb.so',deps/'libz.so.1','-o',runtime/'bin/check'])
            driver.prepare_linux_runtime(runtime,deps,stage,run)
            args=['cmake','-DEXECUTABLES='+str(stage/'bin/check'),'-DLIBRARIES='+str(stage/'lib/liba.so')+';'+str(external/'libb.so'),
                  '-DSEARCH_DIRS='+str(stage/'lib')+';'+str(external),'-DDESTINATION='+str(runtime/'lib'),'-P',ROOT/'tools/package_cpp_runtime.cmake']
            before=subprocess.run(list(map(str,args)),env=clean,capture_output=True,text=True)
            self.assertNotEqual(before.returncode,0);self.assertIn('Multiple conflicting paths',before.stderr)
            result=run([*args[:1],'-DPRIVATE_RUNTIME_DIR='+str(stage/'lib'),*args[1:]])
            self.assertIn('selected staged library',result.stdout)
            self.assertTrue((runtime/'lib/libb.so').is_file())
            self.assertTrue((runtime/'lib/libz.so.1').is_file())
            for path in runtime.rglob('*'):
                if path.is_file() and path.read_bytes()[:4]==b'\x7fELF':
                    run(['patchelf','--set-rpath','$ORIGIN:$ORIGIN/'+os.path.relpath(runtime/'lib',path.parent),path])
            shutil.rmtree(stage);shutil.rmtree(deps);shutil.rmtree(external)
            relocated=root/'relocated';runtime.rename(relocated);run([relocated/'bin/check'])
            driver.check_linux_linkage(relocated/'bin/check',lambda args,**kwargs:run(args).stdout)
            loaded=run(['ldd',relocated/'bin/check']).stdout
            self.assertNotIn('not found',loaded)
            for name in ('libb.so','libz.so.1'):
                row=next(line for line in loaded.splitlines() if name+' =>' in line)
                self.assertIn(str(relocated),row)

    def test_dependency_baseline_matches_checkout(self):
        config = driver.config()
        dependencies = json.loads((ROOT / "cpp/vcpkg.json").read_text())
        self.assertEqual(config["dependencies"]["vcpkg"], dependencies["builtin-baseline"])

    def test_resolve_needs_no_custom_repository_variables(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "outputs"
            with patch.dict("os.environ", {"SUITE_OWNER": "develloup", "GITHUB_OUTPUT": str(output)}):
                driver.resolve()
            rows = dict(line.split("=", 1) for line in output.read_text().splitlines())
            self.assertEqual(rows["common_repository"], "develloup/mt5-trading-common-cpp")
            self.assertEqual(len(rows["lightgbm_ref"]), 40)
            self.assertEqual(rows["indicator_repository"], "develloup/mt5-indicator-cpp")

    def test_fixture_contains_ticks_and_required_m1_partitions(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = fixture.generate(Path(tmp))
            with closing(sqlite3.connect(store / "catalog.sqlite")) as db:
                self.assertEqual(db.execute("PRAGMA application_id").fetchone()[0], 0x4D543532)
                self.assertEqual(db.execute("PRAGMA user_version").fetchone()[0], 2)
                self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])
                rows = db.execute("SELECT s.dataset,s.day,c.path,c.offset,c.size,s.count FROM partition_slices s JOIN chunks c ON c.id=s.chunk_id").fetchall()
            datasets = {tuple(json.loads(row[0])) for row in rows}
            self.assertEqual(datasets, {("dukascopy", "EURUSD", "ticks", "base"),
                                        ("dukascopy", "EURUSD", "candles", "M1")})
            totals = {}
            for dataset, day, filename, offset, size, expected_count in rows:
                data = (store / filename).read_bytes()
                magic, version, year, chunks, file_size = struct.unpack_from("<8sIIQQ", data)
                self.assertEqual((magic, version, year, file_size), (b"MT5CPK01", 1, 2026, len(data)))
                chunk = data[offset:offset+size]
                magic, kind, layout, codec, count, encoded, stored, first, last, digest = struct.unpack_from("<8sIIIIQQqq32s", chunk)
                self.assertEqual((magic, layout, codec, count), (b"MT5CHK01", 0, 0, expected_count))
                self.assertEqual(kind, 1 if json.loads(dataset)[2] == "ticks" else 2)
                self.assertEqual(encoded, count * (72 if kind == 1 else 184))
                self.assertEqual(stored, len(chunk) - 88)
                self.assertEqual(encoded, stored)
                self.assertEqual(first // 86_400_000, day)
                self.assertEqual(last // 86_400_000, day)
                import hashlib
                self.assertEqual(hashlib.sha256(chunk[88:]).digest(), digest)
                totals[dataset] = totals.get(dataset, 0) + count
            self.assertEqual(sorted(totals.values()), [6000, 6000])


if __name__ == "__main__":
    unittest.main()
