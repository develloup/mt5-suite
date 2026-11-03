#!/usr/bin/env python3
"""Separate native builds, install-prefix consumption and relocated package checks."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
KEYS = ("common", "inference", "simulator", "ea")


def prepare_linux_runtime(runtime, dependency_lib, stage, run, extra_dependency_lib=()):
    """Resolve dependencies in a private tree with complete relative RUNPATHs."""
    shutil.copytree(runtime, stage)
    for directory in [dependency_lib, *extra_dependency_lib]:
        for library in sorted(directory.glob("*.so*")):
            target = stage / "lib" / library.name
            if target.exists():
                if target.read_bytes() != library.read_bytes():
                    raise ValueError(f"Conflicting Linux runtime library: {library.name}")
            else:
                shutil.copy2(library, target, follow_symlinks=True)
    # CMake's Linux resolver uses RUNPATH before ldconfig, but SEARCH_DIRS
    # only after ldconfig. Give every staged ELF its complete package path
    # before resolving, including transitive vcpkg dependencies.
    for path in sorted(stage.rglob("*")):
        if path.is_file():
            with path.open("rb") as stream:
                elf = stream.read(4) == b"\x7fELF"
            if elf:
                run(["patchelf", "--set-rpath", "$ORIGIN:$ORIGIN/" + os.path.relpath(stage / "lib", path.parent), path])


def check_linux_linkage(path, run):
    """Check ELF symbol resolution with the packaged search paths, not build paths."""
    clean=os.environ.copy();clean.pop('LD_LIBRARY_PATH',None);clean.pop('LD_PRELOAD',None)
    output=run(['ldd','-r',path],capture=True,env=clean)
    if 'undefined symbol:' in output or 'not found' in output:
        raise ValueError(f'Packaged runtime has unresolved symbols/dependencies: {path}\n{output}')


def config():
    import importlib.util
    spec = importlib.util.spec_from_file_location("marketforge", Path(__file__).with_name("marketforge.py"))
    module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
    lock_path = ROOT / ".marketforge/lock.json"
    declaration = module.validate(module.read(lock_path), locked=True) if lock_path.exists() else module.validate(module.read(ROOT / "suite.json"))
    value = module.cpp_config(declaration)
    for key in KEYS:
        source = value["sources"][key]
        if not re.fullmatch(r"[A-Za-z0-9_.-]+(?:/[A-Za-z0-9_.-]+)?", source["repository"]):
            raise ValueError(f"Invalid repository for {key}")
        if not source["ref"].strip() or "\n" in source["ref"] or "\r" in source["ref"]:
            raise ValueError(f"Missing/invalid ref for {key}")
    for key in ("vcpkg", "lightgbm"):
        if not re.fullmatch(r"[0-9a-f]{40}", value["dependencies"][key]):
            raise ValueError(f"{key} must be pinned to a full commit SHA")
    return value


def resolve():
    value = config()
    owner = os.environ["SUITE_OWNER"]
    if not re.fullmatch(r"[A-Za-z0-9_.-]+", owner):
        raise ValueError("Invalid SUITE_OWNER")
    rows = []
    for key in KEYS:
        source = value["sources"][key]
        repository = source["repository"]
        rows += [f"{key}_repository={repository if '/' in repository else owner + '/' + repository}",
                 f"{key}_ref={source['ref']}"]
    rows += [f"{key}_ref={ref}" for key, ref in value["dependencies"].items()]
    with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as stream:
        stream.write("\n".join(rows) + "\n")


def native_environment(prefix,dependency_prefix,qt_root,windows,base=None):
    """Build/CTest environment only; deployment smoke tests use a clean env."""
    environment=dict(os.environ if base is None else base)
    separator=';' if windows else os.pathsep
    folders=[prefix/'bin',prefix/'lib',dependency_prefix/'bin',dependency_prefix/'lib']
    if windows and qt_root is not None:folders.append(qt_root/'bin')
    environment['PATH']=separator.join([*map(str,folders),environment.get('PATH','')])
    environment['VCPKG_MAX_CONCURRENCY']='2'
    if not windows:environment['LD_LIBRARY_PATH']=os.pathsep.join(map(str,[prefix/'lib',dependency_prefix/'lib']))
    return environment


def build():
    value = config()
    output = ROOT / "cpp-validation"
    if output.exists():
        raise ValueError(f"Use a fresh run directory; already exists: {output}")
    reports = output / "reports"
    reports.mkdir(parents=True)
    log = reports / "commands.log"
    timings = []
    summary = {"success": False, "backend": "LIGHTGBM", "configuration": "Release",
               "tests": {"common": "all", "inference": "all", "ea": "all",
                         "sdk": "installed-package consumer",
                         "simulator": "selected core contracts (see command log)"}}
    windows = sys.platform == "win32"
    triplet = "mt5-x64-windows" if windows else "mt5-x64-linux"
    sources = {key: ROOT / value["sources"][key].get("path", "cpp-sources/" + key) for key in KEYS}
    vcpkg = ROOT / "cpp-deps/vcpkg"
    lightgbm = ROOT / "cpp-deps/lightgbm"
    prefix = output / "install"
    installed = output / "vcpkg-installed"
    dep_prefix = installed / triplet
    qt_hint=os.environ.get('MARKETFORGE_QT_ROOT')
    environment=native_environment(prefix,dep_prefix,Path(qt_hint) if qt_hint else None,windows)


    def run(command, cwd=ROOT, capture=False, env=None):
        command = [str(item) for item in command]
        started = time.monotonic()
        result = None
        with log.open("a", encoding="utf-8") as stream:
            stream.write("\n$ " + repr(command) + "\n")
            stream.flush()
            try:
                result = subprocess.run(command, cwd=cwd, env=environment if env is None else env,
                                        stdout=subprocess.PIPE if capture else stream,
                                        stderr=stream if capture else subprocess.STDOUT,
                                        text=True, encoding="utf-8", errors="replace")
            finally:
                seconds = round(time.monotonic() - started, 3)
                timings.append({"command": command, "seconds": seconds,
                                "returncode": result.returncode if result is not None else None})
                (reports / "command-timings.json").write_text(json.dumps(timings, indent=2), encoding="utf-8")
                stream.write(f"\nElapsed: {seconds:.3f} seconds\n")
        if result.returncode:
            tail = "\n".join(log.read_text(encoding="utf-8").splitlines()[-45:])
            raise RuntimeError(f"Command failed ({result.returncode}); {log}\n{tail}")
        return result.stdout.strip() if capture else None

    def configure(name, source, options=()):
        directory = output / "build" / name
        flags = "/O2 /UNDEBUG" if windows else "-O2 -UNDEBUG"
        run(["cmake", "-S", source, "-B", directory, "-G", "Ninja",
             "-DCMAKE_BUILD_TYPE=Release", f"-DCMAKE_CXX_FLAGS_RELEASE={flags}",
             f"-DCMAKE_INSTALL_PREFIX={prefix}", "-DCMAKE_INSTALL_LIBDIR=lib",
             f"-DCMAKE_PREFIX_PATH={prefix};{dep_prefix};{os.environ.get('MARKETFORGE_QT_ROOT', '')}",
             f"-DCMAKE_TOOLCHAIN_FILE={vcpkg / 'scripts/buildsystems/vcpkg.cmake'}",
             f"-DVCPKG_TARGET_TRIPLET={triplet}", f"-DVCPKG_INSTALLED_DIR={installed}",
             f"-DVCPKG_OVERLAY_TRIPLETS={ROOT / 'cpp/triplets'}",
             "-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreadedDLL",
             "-DVCPKG_MANIFEST_MODE=OFF", "-DBUILD_TESTING=ON",
             "-DCMAKE_INSTALL_RPATH=$ORIGIN;$ORIGIN/../lib",
             *([f"-DCMAKE_PROJECT_INCLUDE={ROOT / 'tools/cmake/MarketForgeVersion.cmake'}",
                f"-DMARKETFORGE_BUILD_INFO={source / '.marketforge/build-info.json'}"]
               if name in KEYS else []), *options])
        return directory

    def compile_and_test(name, source, options=(), targets=(), regex=None):
        print(f"C++ build: {name}", flush=True)
        directory = configure(name, source, options)
        command = ["cmake", "--build", directory, "--parallel", "2"]
        if targets:
            command += ["--target", *targets]
        run(command)
        command = ["ctest", "--test-dir", directory, "--output-on-failure", "--no-tests=error",
                   "--output-junit", reports / f"{name}-tests.xml"]
        if regex:
            command += ["-R", regex]
        run(command)
        run(["cmake", "--install", directory])
        shutil.copyfile(directory / "CMakeCache.txt", reports / f"{name}-CMakeCache.txt")
        return directory

    try:
        resolved = {"suite": value, "resolved_commits": {}}
        for name, source in {**sources, "vcpkg": vcpkg, "lightgbm": lightgbm}.items():
            sha = run(["git", "rev-parse", "HEAD"], cwd=source, capture=True)
            resolved["resolved_commits"][name] = sha
            if name in value["dependencies"] and sha != value["dependencies"][name]:
                raise ValueError(f"{name}: checkout does not match pinned SHA")
        (reports / "sources-resolved.json").write_text(json.dumps(resolved, indent=2), encoding="utf-8")
        if json.loads((ROOT / "cpp/vcpkg.json").read_text())["builtin-baseline"] != value["dependencies"]["vcpkg"]:
            raise ValueError("vcpkg manifest baseline and checkout must match")
        run(["cmake", "--version"])
        qt_root = Path(os.environ.get("MARKETFORGE_QT_ROOT", ""))
        if not (qt_root / "lib/cmake/Qt6/Qt6Config.cmake").is_file():
            raise ValueError("Qt SDK missing: run tools/qt_runtime.py install --cache <directory> first")
        if windows and not (qt_root/'bin/Qt6Core.dll').is_file():
            raise ValueError('Qt SDK incomplete: missing '+str(qt_root/'bin/Qt6Core.dll'))
        if windows:
            run(["cmd", "/c", str(vcpkg / "bootstrap-vcpkg.bat"), "-disableMetrics"])
        else:
            run(["bash", vcpkg / "bootstrap-vcpkg.sh", "-disableMetrics"])
        run([vcpkg / ("vcpkg.exe" if windows else "vcpkg"), "install",
             f"--triplet={triplet}", f"--overlay-triplets={ROOT / 'cpp/triplets'}",
             f"--x-manifest-root={ROOT / 'cpp'}", f"--x-install-root={installed}", "--clean-after-build"])
        shutil.copyfile(installed / "vcpkg/status", reports / "native-dependencies.txt")
        # Compile all public SDK headers and all EAs before LightGBM/Common.
        # vcpkg is already installed once; this step does not rebuild it.
        run([sys.executable, "-X", "utf8", "-I", ROOT / "tools/check_cpp_sdk.py",
             "--sdk-include", sources["simulator"] / "include",
             "--ea-source", sources["ea"] / "src",
             "--inference-include", sources["inference"] / "include",
             "--include", dep_prefix / "include", "--output", reports / "sdk-preflight"])

        # Native CPU LightGBM is independent of the inference DLL. It is built
        # from a pinned checkout, then found as an installed dependency.
        native = configure("lightgbm", lightgbm, ["-DBUILD_TESTING=OFF", "-DBUILD_CLI=OFF",
            "-DBUILD_CPP_TEST=OFF", "-DUSE_GPU=OFF", "-DUSE_CUDA=OFF", "-DUSE_ROCM=OFF",
            "-DUSE_MPI=OFF", "-DUSE_OPENMP=OFF", "-DBUILD_STATIC_LIB=OFF", "-DINSTALL_HEADERS=ON"])
        run(["cmake", "--build", native, "--parallel", "2"])
        run(["cmake", "--install", native])
        compile_and_test("common", sources["common"], ["-DMT5_TRADING_COMMON_BUILD_SHARED=ON"])
        compile_and_test("inference", sources["inference"], ["-DMT5_INFERENCE_MODEL=LIGHTGBM",
            "-DMT5_INFERENCE_DEPENDENCY_MODE=SYSTEM", f"-DLIGHTGBM_ROOT={prefix}",
            "-DMT5_INFERENCE_USE_LOCAL_TRADING_COMMON=OFF",
            "-DMT5_INFERENCE_BUILD_ANALYZE=OFF", "-DMT5_INFERENCE_BUILD_CLI=ON"])
        sim_tests = ["mt5sim_indexed_tick_cursor_contract_test", "mt5sim_copy_rates_closed_contract_test",
                     "mt5sim_profit_factor_text_contract_test", "mt5sim_path_input_validation_test",
                     "mt5sim_sdk_portability_test", "mt5sim_network_contract_test"]
        compile_and_test("simulator", sources["simulator"], ["-DMT5SIM_USE_LOCAL_TRADING_COMMON=OFF",
            "-DMT5SIM_BUILD_GUI=ON",
            "-DMT5SIM_ENABLE_OPENCL=OFF", "-DMT5SIM_ENABLE_ONNX=OFF"],
            ["mt5sim-cpp", "mt5sim-gui", "mt5sim_qt_ulong_contract_test", *sim_tests], r"^mt5sim\.(indexed_tick_cursor_contract|copy_rates_closed_contract|profit_factor_text_contract|path_input_validation|sdk_portability|network_contract|qt_ulong_contract)$")
        compile_and_test("ea", sources["ea"], [f"-DMT5_INFERENCE_INCLUDE_DIR={prefix / 'include'}"])
        compile_and_test("sdk-consumer", ROOT / "cpp/sdk-consumer")
        # Packaging uses a copy. Source/build/install directories are not added
        # to the relocated smoke-test loader environment.
        runtime = output / "runtime"
        (runtime / "bin").mkdir(parents=True)
        (runtime / "lib").mkdir()
        shutil.copytree(prefix / "bin", runtime / "bin", dirs_exist_ok=True)
        for path in (prefix / "lib").glob("*.so*"):
            shutil.copy2(path, runtime / "lib" / path.name, follow_symlinks=True)
        exe_suffix = ".exe" if windows else ""
        inference_name = "mt5_inference.dll" if windows else "libmt5_inference.so"
        inference_path = runtime / ("bin" if windows else "lib") / inference_name
        if not inference_path.is_file():
            raise ValueError(f"Missing installed inference shared library: {inference_path}")
        import importlib.util
        qt_spec = importlib.util.spec_from_file_location("qt_runtime", ROOT / "tools/qt_runtime.py")
        qt_module = importlib.util.module_from_spec(qt_spec); qt_spec.loader.exec_module(qt_module)
        qt_module.deploy(qt_root, runtime, run)
        modules = sorted((runtime / "bin/eas").glob("*.dll" if windows else "*.so"))
        libraries = sorted((runtime / ("bin" if windows else "lib")).glob("*.dll" if windows else "*.so*"))
        loadable = modules + sorted((runtime / "bin/plugins").rglob("*.dll" if windows else "*.so"))
        scan = runtime
        # Qt plugins live below bin/plugins, while their Qt DLLs are in bin.
        # Resolve them from the actual package before the producer prefixes.
        search_dirs = [runtime / "bin", prefix / "bin", prefix / "lib", dep_prefix / "bin", dep_prefix / "lib"]
        if windows:
            # Resolve extra DLL dependencies of explicitly deployed Qt plugins.
            search_dirs.append(qt_root / "bin")
        if not windows:
            scan = output / "linux-dependency-scan"
            prepare_linux_runtime(runtime, dep_prefix / "lib", scan, run, [qt_root / "lib"])
            libraries = [scan / p.relative_to(runtime) for p in libraries]
            loadable = [scan / p.relative_to(runtime) for p in loadable]
            search_dirs = [scan / "lib"]
        run(["cmake", f"-DEXECUTABLES={scan / 'bin' / ('mt5sim-cpp' + exe_suffix)};{scan / 'bin' / ('mt5-inference-cli' + exe_suffix)};{scan / 'bin' / ('mt5sim-gui' + exe_suffix)}",
             "-DLIBRARIES=" + ";".join(str(p) for p in libraries),
             "-DMODULES=" + ";".join(str(p) for p in loadable),
             "-DSEARCH_DIRS=" + ";".join(map(str, search_dirs)),
             "-DPRIVATE_RUNTIME_DIR=" + (str(scan / "lib") if not windows else ""),
             f"-DDESTINATION={runtime / ('bin' if windows else 'lib')}",
             "-P", ROOT / "tools/package_cpp_runtime.cmake"])
        if not windows:
            for path in runtime.rglob("*"):
                if not path.is_file():
                    continue
                with path.open("rb") as binary:
                    elf = binary.read(4) == b"\x7fELF"
                if elf:
                    run(["patchelf", "--set-rpath", "$ORIGIN:$ORIGIN/" + os.path.relpath(runtime / "lib", path.parent), path])
            shutil.rmtree(scan)
            # SONAME selection is only valid if the complete ELF closure still
            # resolves. This checks system-to-private dependency edges too.
            for binary in [runtime/'bin'/name for name in ('mt5sim-cpp','mt5-inference-cli','mt5sim-gui')]:
                check_linux_linkage(binary, run)
            for plugin in sorted((runtime/'bin/plugins').rglob('*.so')):
                check_linux_linkage(plugin, run)
        # Retain third-party redistribution notices next to the binaries.
        for notice in (dep_prefix / "share").glob("*/copyright"):
            destination = runtime / "licenses" / notice.parent.name
            destination.mkdir(parents=True, exist_ok=True)
            shutil.copy2(notice, destination / "copyright")
        (runtime / "licenses/lightgbm").mkdir(parents=True, exist_ok=True)
        shutil.copy2(lightgbm / "LICENSE", runtime / "licenses/lightgbm/LICENSE")
        clean = os.environ.copy()
        clean.pop("LD_LIBRARY_PATH", None)
        clean.pop("LD_PRELOAD", None)
        for variable in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QTDIR"):
            clean.pop(variable, None)
        clean["QT_QPA_PLATFORM"] = "offscreen"
        if windows:
            system = Path(os.environ["SystemRoot"])
            clean["PATH"] = os.pathsep.join(map(str, [runtime / "bin", system / "System32", system]))
        smoke = output / "smoke-cwd"
        smoke.mkdir()
        run([runtime / "bin" / ("mt5sim-cpp" + exe_suffix), "--help"], cwd=smoke, env=clean)
        run([runtime / "bin" / ("mt5sim-gui" + exe_suffix), "--help"], cwd=smoke, env=clean)
        info = run([runtime / "bin" / ("mt5-inference-cli" + exe_suffix), "--library", inference_path, "--info"], cwd=smoke, env=clean, capture=True)
        if "lightgbm" not in info.lower():
            raise ValueError(f"Installed inference has wrong backend: {info}")
        if not modules:
            raise ValueError("EA package is empty")
        for module in modules:
            if windows:
                exports = run(["dumpbin", "/nologo", "/exports", module], capture=True)
                (reports / (module.name + ".exports.txt")).write_text(exports, encoding="utf-8")
                import re
                if not re.search(r"\bmt5sim_get_ea_api\b", exports):
                    raise ValueError(f"EA DLL does not export mt5sim_get_ea_api: {module}")
            run([runtime / "bin" / ("mt5sim-cpp" + exe_suffix), "ea", "check", module, "--library-path", inference_path.parent], cwd=smoke, env=clean)
        (reports / "runtime-smoke.json").write_text(json.dumps({"inference": info, "ea_modules": [p.name for p in modules]}, indent=2), encoding="utf-8")
        run([sys.executable, "-X", "utf8", "-I", ROOT / "tools/verify_cpp_versions.py",
             "--runtime", runtime, "--lock", ROOT / ".marketforge/lock.json",
             "--output", reports / "marketforge-versions.json"], cwd=smoke, env=clean)
        # Real CLI replay through Common's indexed store and the actual EA/DLL.
        import importlib.util
        fixture_spec = importlib.util.spec_from_file_location("cpp_fixture", ROOT / "tools/cpp_integration_fixture.py")
        fixture = importlib.util.module_from_spec(fixture_spec)
        fixture_spec.loader.exec_module(fixture)
        fixture_root = output / "integration-data"
        fixture_store = fixture.generate(fixture_root)
        model = ROOT / "cpp/fixtures/lightgbm"
        native_report = reports / "integration"
        native_report.mkdir()
        model_ea = runtime / "bin/eas" / ("model_inference_ea.dll" if windows else "model_inference_ea.so")
        run([runtime / "bin" / ("mt5sim-cpp" + exe_suffix), "run",
             "--root-dir", fixture_root, "--market-data-dir", fixture_store,
             "--market-data-provider", "dukascopy", "--ea", model_ea,
             "--library-path", inference_path.parent, "--symbol", "EURUSD", "--timeframe", "M5",
             "--ea-config", "ModelDirectory=" + str(model),
             "--start", "05.01.2026", "--end", "10.01.2026", "--output-dir", native_report],
             cwd=smoke, env=clean)
        result = json.loads((native_report / "report.json").read_text(encoding="utf-8"))
        if result.get("status") != "completed" or result.get("metrics", {}).get("trades", 0) <= 0:
            raise ValueError(f"Integration replay did not execute trades: {result}")
        # SDK contains the install tree and dependency SDKs, independently of
        # the producer source/build trees. Runtime DLLs remain the same build.
        sdk = output / "sdk"
        shutil.copytree(prefix, sdk)
        shutil.copytree(runtime / "licenses", sdk / "licenses", dirs_exist_ok=True)
        shutil.copytree(dep_prefix, sdk / "dependencies", ignore=shutil.ignore_patterns("debug", "tools"))
        if windows:
            mt5 = output / "mt5/MQL5/Libraries"
            mt5.mkdir(parents=True)
            shutil.copy2(inference_path, mt5 / inference_name)
            shutil.copytree(runtime / "licenses", output / "mt5/licenses", dirs_exist_ok=True)
            run(["cmake", f"-DLIBRARIES={inference_path}",
                 f"-DSEARCH_DIRS={runtime / 'bin'};{prefix / 'bin'};{dep_prefix / 'bin'}",
                 f"-DDESTINATION={mt5}", "-P", ROOT / "tools/package_cpp_runtime.cmake"])
            if hashlib.sha256(inference_path.read_bytes()).digest() != hashlib.sha256((mt5 / inference_name).read_bytes()).digest():
                raise ValueError("Simulator/MT5 inference DLLs differ")
        packages = output / "packages"
        packages.mkdir()
        for name in ("runtime", "sdk", *(('mt5',) if windows else ())):
            folder = output / name
            shutil.copyfile(reports / "sources-resolved.json", folder / "sources-resolved.json")
            shutil.copyfile(ROOT / ".marketforge/lock.json", folder / "suite.lock.json")
            hashes = {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest()
                      for p in folder.rglob("*") if p.is_file()}
            (folder / "SHA256SUMS.json").write_text(json.dumps(hashes, indent=2), encoding="utf-8")
            platform_name = "windows-x64" if windows else "linux-x64"
            version = json.loads((ROOT / ".marketforge/lock.json").read_text(encoding="utf-8"))["version"]
            shutil.make_archive(str(packages / f"marketforge-{version}-{name}-{platform_name}-lightgbm"), "zip", folder)
        summary["success"] = True
    except Exception as exc:
        summary["error"] = repr(exc)
        raise
    finally:
        (reports / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("resolve", "build"))
    args = parser.parse_args()
    resolve() if args.command == "resolve" else build()
