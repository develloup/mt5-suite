#!/usr/bin/env python3
"""Separate native builds, install-prefix consumption and relocated package checks."""
import argparse
import importlib.util
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))
import replay_fixture_transport as replay_fixture
KEYS = ("common", "inference", "simulator", "ea", "indicator")
spec = importlib.util.spec_from_file_location("marketforge", ROOT / "tools/marketforge.py")
mf = importlib.util.module_from_spec(spec); spec.loader.exec_module(mf)
sdk_spec = importlib.util.spec_from_file_location("sdk_release", ROOT / "tools/sdk_release.py")
sdk_release = importlib.util.module_from_spec(sdk_spec); sdk_spec.loader.exec_module(sdk_release)


def verify_relocated_ea_paths(runtime, output, clean, smoke, windows, run, lock=None):
    """Use the real packaged EA outside bin/eas, with the installer's path contract."""
    suffix = ".exe" if windows else ""
    executable = runtime / "bin" / ("mt5sim-cpp" + suffix)
    source = runtime / "bin/eas" / ("model_inference_ea.dll" if windows else "model_inference_ea.so")
    # The first path reproduces RC23. The second includes characters outside
    # the usual Western Windows ANSI code page. Do not normalize these names.
    for label in ("User data ü", "User data 日本"):
        user = output / "unicode-ea-probe" / label / "MarketForge"
        module = mf.workspace.path(lock, user, "experts") / source.name
        module.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, module)
        if mf.file_sha256(module) != mf.file_sha256(source):
            raise ValueError(f"Relocated EA differs from runtime EA: {module}")
        for family in mf.INFERENCE_FAMILIES:
            selected = {**clean, "MARKETFORGE_HOME": str(user), "MARKETFORGE_INFERENCE_BACKEND": family}
            mf.console_print(f"Relocated EA check: backend={family}, module={module}")
            text = run([executable, "ea", "check", module], cwd=smoke, env=selected, capture=True, timeout=90)
            if "EA OK" not in text or label not in text:
                raise ValueError(f"Relocated EA check lost success or Unicode path: {family}: {text}")


def backend_environment(base, native, variant, windows):
    env = base.copy()
    folders = [root / folder for root in (variant, native) for folder in ("bin", "lib", "lib64")]
    var = "PATH" if windows else "LD_LIBRARY_PATH"
    env[var] = (";" if windows else ":").join([*map(str, folders), env.get(var, "")])
    return env


def python_torch_binding(name):
    """Python extension libraries are not native LibTorch runtime roots."""
    return bool(re.fullmatch(r"(?:lib)?torch_python(?:\.so(?:\..*)?|\.dll)", name, re.IGNORECASE))


def stage_native_notices(runtime, sdk_root, family):
    """Keep vendor notices independently of the selected binary closure."""
    destination = runtime / "licenses" / family
    names = {"license", "license.txt", "license.md", "notice", "notice.txt",
             "notice.md", "copying", "copyright", "third_party_notices.txt"}
    found = []
    for path in sorted(sdk_root.rglob("*")):
        relative = path.relative_to(sdk_root)
        if not path.is_file() or not path.stat().st_size:
            continue
        if (path.name.lower() not in names and
                not any(part.lower() in {"licenses", "license", "notices"}
                        for part in relative.parts[:-1])):
            continue
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)
        found.append(relative.as_posix())
    if not found:
        raise ValueError(f"Missing redistribution notices for {family}: {sdk_root}")
    mf.console_print(f"Redistribution notices for {family}: {', '.join(found)}")


def stage_inference(runtime, native, variant, family, windows, run, extra_search=(), lock=None):
    target = mf.inference_paths(runtime, lock if lock is not None else {"inference_backends": {}}, windows)[family]
    target.parent.mkdir(parents=True)
    source = variant / ("bin" if windows else "lib") / target.name
    shutil.copy2(source, target)
    shared = runtime / ("bin" if windows else "lib")
    # Candidates are not roots. Resolve only the installed inference library's
    # dependency closure in a disposable, backend-private search tree.
    with tempfile.TemporaryDirectory(prefix="inference-scan-", dir=target.parent.parent) as directory:
        scan = Path(directory)
        root = scan / target.name
        shutil.copy2(source, root)
        folders = [native / name for name in ("bin", "lib", "lib64")]
        if windows and os.environ.get("VCToolsRedistDir"):
            folders.extend(sorted((Path(os.environ["VCToolsRedistDir"]) / "x64").glob("Microsoft.VC*.CRT")))
        for folder in folders:
            for library in sorted(folder.glob("*.dll" if windows else "*.so*")):
                if not library.is_file():
                    continue
                destination = scan / library.name
                if destination.exists():
                    if mf.file_sha256(destination) != mf.file_sha256(library):
                        raise ValueError(f"Conflicting {family} library: {library.name}")
                else:
                    shutil.copy2(library, destination, follow_symlinks=True)
        if not windows:
            for path in scan.iterdir():
                with path.open("rb") as stream:
                    elf = stream.read(4) == b"\x7fELF"
                if elf:
                    run(["patchelf", "--set-rpath", "$ORIGIN:" + ":".join(str(p.resolve()) for p in (shared, *extra_search)), path])
        run(["cmake", "-DLIBRARIES=" + str(root),
             "-DSEARCH_DIRS=" + ";".join(map(str, [scan, shared, *extra_search])),
             "-DPRIVATE_RUNTIME_DIR=" + str(scan),
             "-DDESTINATION=" + str(target.parent), "-P", ROOT / "tools/package_cpp_runtime.cmake"],
            env={k: v for k, v in os.environ.items() if k not in ("LD_LIBRARY_PATH", "LD_PRELOAD")})
    def patch_runpaths():
        if not windows:
            for path in target.parent.iterdir():
                if path.is_file():
                    with path.open("rb") as stream:
                        elf = stream.read(4) == b"\x7fELF"
                    if elf:
                        run(["patchelf", "--set-rpath", "$ORIGIN:$ORIGIN/" +
                             os.path.relpath(shared, path.parent), path])
    if family == "pytorch" and any(python_torch_binding(p.name) for p in target.parent.iterdir()):
        raise ValueError("Native PyTorch runtime unexpectedly depends on Python bindings")
    patch_runpaths()
    if not windows:
        for lib in target.parent.glob("*.so*"):
            check_linux_linkage(lib, run)
    return target



def prepare_linux_runtime(runtime, dependency_lib, stage, run, extra_dependency_lib=()):
    """Resolve dependencies in a private tree with complete relative RUNPATHs."""
    shutil.copytree(runtime, stage)
    for directory in [dependency_lib, *extra_dependency_lib]:
        for library in sorted(directory.glob("*.so*")):
            target = stage / "lib" / library.name
            if target.exists():
                if mf.file_sha256(target) != mf.file_sha256(library):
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
    for key in value["sources"]:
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
    for key in value["sources"]:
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


def production_preset(windows):
    return "release-windows" if windows else "release-linux"


def compiler_cache_options(windows):
    """Opt-in compiler cache; never replace the actual compiler or linker."""
    if windows or os.environ.get("MF_USE_CCACHE") != "1":
        return []
    launcher = shutil.which("ccache")
    if not launcher:
        raise ValueError("MF_USE_CCACHE requires ccache on PATH")
    return [f"-DCMAKE_{language}_COMPILER_LAUNCHER={launcher}" for language in ("C", "CXX")]


def configure_command(name, source, directory, prefix, dep_prefix, installed,
                      vcpkg, qt_root, windows, options=(), compiler_pair=None):
    flags = "/O2 /UNDEBUG" if windows else "-O2 -UNDEBUG"
    triplet = "mt5-x64-windows" if windows else "mt5-x64-linux"
    preset = production_preset(windows)
    command = ["cmake", "--preset", preset] if name in KEYS or name.startswith("inference-") else ["cmake", "-G", "Ninja"]
    return [*command, "-S", source, "-B", directory,
            "-DCMAKE_BUILD_TYPE=Release", f"-DCMAKE_CXX_FLAGS_RELEASE={flags}",
            f"-DCMAKE_INSTALL_PREFIX={prefix}", "-DCMAKE_INSTALL_LIBDIR=lib",
            f"-DCMAKE_PREFIX_PATH={prefix};{dep_prefix};{qt_root}",
            f"-DCMAKE_TOOLCHAIN_FILE={vcpkg / 'scripts/buildsystems/vcpkg.cmake'}",
            f"-DVCPKG_TARGET_TRIPLET={triplet}", f"-DVCPKG_INSTALLED_DIR={installed}",
            f"-DVCPKG_OVERLAY_TRIPLETS={ROOT / 'cpp/triplets'}",
            "-DCMAKE_MSVC_RUNTIME_LIBRARY=MultiThreadedDLL",
            "-DVCPKG_MANIFEST_MODE=OFF", "-DBUILD_TESTING=ON",
            "-DCMAKE_INSTALL_RPATH=$ORIGIN;$ORIGIN/../lib",
            "-DCMAKE_FIND_USE_PACKAGE_REGISTRY=OFF", "-DCMAKE_FIND_USE_SYSTEM_PACKAGE_REGISTRY=OFF",
            *([f"-DCMAKE_C_COMPILER={compiler_pair[0]}", f"-DCMAKE_CXX_COMPILER={compiler_pair[1]}"] if compiler_pair else
              ([] if windows else [f"-DCMAKE_C_COMPILER={os.environ.get('CC', 'gcc-14')}", f"-DCMAKE_CXX_COMPILER={os.environ.get('CXX', 'g++-14')}"])),
            *([f"-DCMAKE_PROJECT_INCLUDE={ROOT / 'tools/cmake/MarketForgeVersion.cmake'}",
               f"-DMARKETFORGE_BUILD_INFO={source / '.marketforge/build-info.json'}",
               "-DMARKETFORGE_SDK_SYMBOLS=ON"]
              if name in KEYS or name.startswith("inference-") else []), *compiler_cache_options(windows), *options]


def compiler_identity(directory, windows):
    # CMake records the compiler actually selected after toolchain processing.
    files = list((directory / "CMakeFiles").glob("*/CMakeCXXCompiler.cmake"))
    if len(files) != 1:
        raise ValueError(f"Missing/ambiguous compiler identity in {directory}")
    data = files[0].read_text(encoding="utf-8")
    fields = {}
    for key in ("COMPILER", "COMPILER_ID", "COMPILER_VERSION"):
        match = re.search(r'^set\(CMAKE_CXX_' + key + r' "([^"]+)"\)', data, re.MULTILINE)
        if not match:
            raise ValueError(f"Missing CMake compiler field: {key}")
        fields[key.lower()] = match.group(1)
    if windows:
        valid = fields["compiler_id"] == "MSVC"
    else:
        valid = fields["compiler_id"] == "GNU" and int(fields["compiler_version"].split(".")[0]) >= 14
    if not valid:
        raise ValueError(f"Unexpected production compiler: {fields}")
    return fields


def stage_programs(prefix, runtime, windows, lock=None):
    """Retain the archive layout until the installer layout is migrated."""
    suffix = "*.dll" if windows else "*.so"
    groups = {}
    for key, target in (("experts", "eas"), ("indicators", "indicators")):
        folder = mf.workspace.name(lock, key)
        modules = sorted((prefix / folder).glob(suffix))
        if not modules:
            raise ValueError(f"Missing staged {folder} modules")
        destination = runtime / "bin" / target
        destination.mkdir(parents=True)
        for module in modules:
            shutil.copy2(module, destination / module.name)
        groups[target] = sorted(destination.glob(suffix))
    return groups


def compiler_cache_stats():
    try:
        result = subprocess.run(['ccache', '--print-stats'], capture_output=True,
                                text=True, check=True, timeout=30)
        return {'status': 'available', 'counters': {
            key: int(value) for key, value in (line.split() for line in result.stdout.splitlines())}}
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return {'status': 'unavailable', 'reason': type(exc).__name__}


def build():
    value = config()
    if set(value["sources"]) != set(KEYS):
        raise ValueError("Current native recipe requires all five C++ components; rebuild historical releases with their original Suite recipe")
    if set(value.get("inference_backends", {})) != set(mf.INFERENCE_FAMILIES):
        raise ValueError("Current release requires all four inference backends")
    lock = mf.read(ROOT / ".marketforge/lock.json")
    mf.workspace.layout(lock, required=True)
    output = ROOT / "cpp-validation"
    if output.exists():
        raise ValueError(f"Use a fresh run directory; already exists: {output}")
    reports = output / "reports"
    reports.mkdir(parents=True)
    log = reports / "commands.log"
    timings = []
    summary = {"success": False, "backends": list(mf.INFERENCE_FAMILIES), "configuration": "Release",
               "tests": {"common": "all", "inference": "all", "ea": "all", "indicator": "all",
                         "sdk": "installed-package consumer",
                         "simulator": "all registered native contracts"}}
    windows = sys.platform == "win32"
    triplet = "mt5-x64-windows" if windows else "mt5-x64-linux"
    sources = {key: ROOT / value["sources"][key].get("path", "cpp-sources/" + key) for key in KEYS}
    vcpkg = ROOT / "cpp-deps/vcpkg"
    lightgbm = ROOT / "cpp-deps/lightgbm"
    preset = production_preset(windows)
    prefix = output / preset
    summary["preset"] = preset
    summary["compilers"] = {}
    installed = output / "vcpkg-installed"
    dep_prefix = installed / triplet
    qt_hint=os.environ.get('MARKETFORGE_QT_ROOT')
    environment=native_environment(prefix,dep_prefix,Path(qt_hint) if qt_hint else None,windows)
    environment["MT5_SDK_ROOT"] = str(output)
    def run(command, cwd=ROOT, capture=False, env=None, timeout=None):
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
                                        text=True, encoding="utf-8", errors="replace",
                                        **({"timeout": timeout} if timeout is not None else {}))
            finally:
                seconds = round(time.monotonic() - started, 3)
                timings.append({"command": command, "seconds": seconds,
                                "returncode": result.returncode if result is not None else None})
                (reports / "command-timings.json").write_text(json.dumps(timings, indent=2), encoding="utf-8")
                stream.write(f"\nElapsed: {seconds:.3f} seconds\n")
        if result.returncode:
            if any(str(item).endswith("check_cpp_sdk.py") for item in command):
                for row in json.loads((reports / "sdk-preflight/sdk-preflight.json").read_text(encoding="utf-8")) if (reports / "sdk-preflight/sdk-preflight.json").is_file() else []:
                    if row["ok"]:
                        continue
                    probe = reports / "sdk-preflight" / row["log"]
                    diagnostics = probe.read_text(encoding="utf-8")
                    if diagnostics:
                        mf.console_print(f"--- {row['case']} ({probe.name}) ---\n{diagnostics}")
            tail = "\n".join(log.read_text(encoding="utf-8").splitlines()[-45:])
            raise RuntimeError(f"Command failed ({result.returncode}); {log}\n{tail}")
        return result.stdout.strip() if capture else None

    def configure(name, source, options=(), env=None):
        directory = output / "build" / name
        run(configure_command(name, source, directory, prefix, dep_prefix, installed,
                              vcpkg, qt_hint or "", windows, options, compiler_pair=pair), cwd=source, env=env)
        identity = compiler_identity(directory, windows)
        if (not Path(identity["compiler"]).samefile(pair[1]) or
                identity["compiler_version"] != expected_compiler["compiler_version"]):
            raise ValueError(f"{name}: selected compiler differs from production pair: {identity}")
        summary["compilers"][name] = identity
        shutil.copyfile(directory / "CMakeCache.txt", reports / f"{name}-CMakeCache.txt")
        return directory

    def compile_and_test(name, source, options=(), env=None):
        print(f"C++ build: {name}", flush=True)
        directory = configure(name, source, options, env)
        command = ["cmake", "--build", directory, "--parallel", "2"]
        run(command, env=env)
        command = ["ctest", "--test-dir", directory, "--output-on-failure", "--no-tests=error",
                   "--output-junit", reports / f"{name}-tests.xml"]
        try:
            run(command, env=env)
        except RuntimeError:
            # The generic command tail omits early failing CTests. Preserve and
            # print the complete CTest output (including failed assertions).
            diagnostics = directory / "Testing" / "Temporary"
            for filename in ("LastTest.log", "LastTestsFailed.log"):
                source_log = diagnostics / filename
                if source_log.is_file():
                    shutil.copyfile(source_log, reports / f"{name}-{filename}")
            test_log = reports / f"{name}-LastTest.log"
            if test_log.is_file():
                mf.console_print(test_log.read_text(encoding="utf-8", errors="replace"))
            raise
        test_contract = mf.component_tests
        component = name + "_cpp"
        if test_contract.enabled(lock) and component in test_contract.NATIVE_REPORTS:
            summary.setdefault("component_tests", {})[component] = test_contract.receipt(
                lock["components"][component], reports / test_contract.NATIVE_REPORTS[component])
        run(["cmake", "--install", directory], env=env)
        shutil.copyfile(directory / "CMakeCache.txt", reports / f"{name}-CMakeCache.txt")
        return directory

    try:
        pair = tuple(shutil.which(os.environ.get(key, default)) for key, default in
                     zip(("CC", "CXX"), ("cl", "cl") if windows else ("gcc-14", "g++-14")))
        if not all(pair):
            raise ValueError(f"Production compiler pair unavailable: {pair}")
        environment.update(CC=pair[0], CXX=pair[1])
        mf.console_print(f"Production compiler pair: {pair}")
        resolved = {"suite": value, "resolved_commits": {}}
        for name, source in {**sources, "vcpkg": vcpkg, "lightgbm": lightgbm}.items():
            sha = run(["git", "rev-parse", "HEAD"], cwd=source, capture=True)
            resolved["resolved_commits"][name] = sha
            expected = value["dependencies"].get(name, value["sources"].get(name, {}).get("ref"))
            if sha != expected:
                raise ValueError(f"{name}: checkout does not match pinned SHA")
        (reports / "sources-resolved.json").write_text(json.dumps(resolved, indent=2), encoding="utf-8")
        if json.loads((ROOT / "cpp/vcpkg.json").read_text())["builtin-baseline"] != value["dependencies"]["vcpkg"]:
            raise ValueError("vcpkg manifest baseline and checkout must match")
        run(["cmake", "--version"])
        if mf.component_tests.enabled(lock):
            summary["conventions"] = mf.load_tool("component_qualification").verify_conventions(
                lock, ROOT, mf, run)
        # Fail before vcpkg or any backend compilation if the selected pair
        # cannot configure a C/C++ project with the production generator.
        probe = output / "compiler-probe"
        probe.mkdir()
        (probe / "CMakeLists.txt").write_text(
            "cmake_minimum_required(VERSION 3.28)\nproject(CompilerProbe LANGUAGES C CXX)\n",
            encoding="utf-8")
        run(["cmake", "-S", probe, "-B", probe / "build", "-G", "Ninja",
             f"-DCMAKE_C_COMPILER={pair[0]}", f"-DCMAKE_CXX_COMPILER={pair[1]}"])
        expected_compiler = compiler_identity(probe / "build", windows)
        qt_root = Path(os.environ.get("MARKETFORGE_QT_ROOT", ""))
        if not (qt_root / "lib/cmake/Qt6/Qt6Config.cmake").is_file():
            raise ValueError("Qt SDK missing: run tools/qt_runtime.py install --cache <directory> first")
        if windows and not (qt_root/'bin/Qt6Core.dll').is_file():
            raise ValueError('Qt SDK incomplete: missing '+str(qt_root/'bin/Qt6Core.dll'))
        # Vendor SDKs need no vcpkg or native compilation. Fail early on
        # download errors and reuse the installed SDKs in the backend loop.
        runtime = output / "runtime"
        for family in ("catboost", "pytorch"):
            run([sys.executable, sources["inference"] / "tools/build_native_dependencies.py",
                 "--preset", preset, "--backend", family, "--jobs", "2"],
                cwd=sources["inference"], env=environment)
            stage_native_notices(runtime, prefix / "native" / family, family)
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
             "--compiler", environment["CXX"],
             "--inference-include", sources["inference"] / "include",
             "--include", dep_prefix / "include", "--output", reports / "sdk-preflight"])

        # Native CPU LightGBM is independent of the inference DLL. It is built
        # from a pinned checkout, then found as an installed dependency.
        lightgbm_sdk = prefix / "native/lightgbm"
        native = configure("lightgbm", lightgbm, [f"-DCMAKE_INSTALL_PREFIX={lightgbm_sdk}", "-DBUILD_TESTING=OFF", "-DBUILD_CLI=OFF",
            "-DBUILD_CPP_TEST=OFF", "-DUSE_GPU=OFF", "-DUSE_CUDA=OFF", "-DUSE_ROCM=OFF",
            "-DUSE_MPI=OFF", "-DUSE_OPENMP=OFF", "-DBUILD_STATIC_LIB=OFF", "-DINSTALL_HEADERS=ON"])
        run(["cmake", "--build", native, "--parallel", "2"])
        run(["cmake", "--install", native])
        common_build = compile_and_test("common", sources["common"], ["-DMT5_TRADING_COMMON_BUILD_SHARED=ON"])
        provenance = {"lightgbm": {"backend": "lightgbm", "version": value["inference_backends"]["lightgbm"],
                      "preset": preset, "mode": "source", "commit": resolved["resolved_commits"]["lightgbm"]}}
        shutil.copy2(lightgbm / "LICENSE", lightgbm_sdk / "LICENSE")
        mf.write(lightgbm_sdk / "mt5-native-sdk.json", provenance["lightgbm"])
        variants = {}
        staged = {}
        for family in mf.INFERENCE_FAMILIES:
            sdk_root = prefix / "native" / family
            if family != "lightgbm":
                if family == "xgboost":
                    run([sys.executable, sources["inference"] / "tools/build_native_dependencies.py",
                         "--preset", preset, "--backend", family, "--jobs", "2"],
                        cwd=sources["inference"], env=environment)
                    identity = compiler_identity(sources["inference"] / f"build-xgboost-{preset}" / "build", windows)
                    if (not Path(identity["compiler"]).samefile(pair[1]) or
                            identity["compiler_version"] != expected_compiler["compiler_version"]):
                        raise ValueError(f"XGBoost compiler differs from production pair: {identity}")
                    summary["compilers"]["xgboost"] = identity
                provenance[family] = mf.read(sdk_root / "mt5-native-sdk.json")
            if family in ("lightgbm", "xgboost"):
                stage_native_notices(runtime, sdk_root, family)
            variant_dir = prefix / "inference" / family
            variants[family] = variant_dir
            variant_env = backend_environment(environment, sdk_root, variant_dir, windows)
            compile_and_test("inference-" + family, sources["inference"], [
                f"-DCMAKE_INSTALL_PREFIX={variant_dir}", "-DMT5_INFERENCE_BUILD_ALL_MODELS=OFF",
                f"-DMT5_INFERENCE_MODEL={family.upper()}",
                "-DMT5_INFERENCE_LIGHTGBM_BOOTSTRAP_PRESET=", "-DMT5_INFERENCE_NATIVE_BOOTSTRAP_PRESET=",
                "-DMT5_INFERENCE_DEPENDENCY_MODE=SYSTEM",
                f"-DMT5_INFERENCE_LIGHTGBM_SDK_ROOT={lightgbm_sdk}",
                f"-DMT5_INFERENCE_NATIVE_SDK_ROOT={sdk_root if family != 'lightgbm' else ''}",
                "-DMT5_INFERENCE_USE_LOCAL_TRADING_COMMON=OFF",
                "-DMT5_INFERENCE_BUILD_ANALYZE=OFF", "-DMT5_INFERENCE_BUILD_CLI=ON"], env=variant_env)
            print(f"Qualifying native runtime closure: {family}", flush=True)
            staged[family] = stage_inference(runtime, sdk_root, variant_dir, family, windows, run,
                extra_search=(prefix / "bin", prefix / "lib", dep_prefix / "bin", dep_prefix / "lib"), lock=lock)
        mf.validate_native_provenance(lock, provenance, windows)
        if "native_backend_provenance" in lock:
            platform_name = "windows" if windows else "linux"
            if provenance != lock["native_backend_provenance"][platform_name]:
                raise ValueError("Native SDK provenance differs from the RC")
        summary["native_backend_provenance"] = provenance
        # Let the Simulator's own CMake/CTest registry determine its coverage.
        # Python benchmark integration runs in the Python base cells.
        compile_and_test("simulator", sources["simulator"], ["-DMT5SIM_USE_LOCAL_TRADING_COMMON=OFF",
            "-DMT5SIM_BUILD_GUI=ON", f"-DPython3_EXECUTABLE={sys.executable}",
            "-DMT5SIM_ENABLE_OPENCL=OFF", "-DMT5SIM_ENABLE_ONNX=OFF"],
            env={**environment, "QT_QPA_PLATFORM": "offscreen"})
        compile_and_test("ea", sources["ea"], [f"-DMT5_INFERENCE_INCLUDE_DIR={variants['lightgbm'] / 'include'}",
            "-DMT5SIM_GUI_PROGRAM_ROOT="])
        compile_and_test("indicator", sources["indicator"], ["-DMT5SIM_GUI_PROGRAM_ROOT="])
        consumers = {}
        for family, variant in variants.items():
            consumers[family] = compile_and_test("sdk-consumer-" + family, ROOT / "cpp/sdk-consumer", [
                f"-Dmt5-inference_DIR={variant / 'lib/cmake/mt5-inference'}",
                f"-DEXPECTED_INFERENCE_FAMILY={family.upper()}"],
                env=backend_environment(environment, prefix / "native" / family, variant, windows))
        consumer = consumers["lightgbm"]
        # Packaging uses a copy. Source/build/install directories are not added
        # to the relocated smoke-test loader environment.
        runtime = output / "runtime"
        (runtime / "bin").mkdir(parents=True)
        (runtime / "lib").mkdir()
        shutil.copytree(prefix / "bin", runtime / "bin", dirs_exist_ok=True)
        if (prefix / "share").is_dir():
            shutil.copytree(prefix / "share", runtime / "share")
        for path in (prefix / "lib").glob("*.so*"):
            shutil.copy2(path, runtime / "lib" / path.name, follow_symlinks=True)
        if not windows:
            for library, package in (("libstdc++.so.6", "libstdc++6"), ("libgcc_s.so.1", "libgcc-s1")):
                compiler_lib = Path(run([environment["CXX"], "-print-file-name=" + library], capture=True))
                if not compiler_lib.is_absolute() or not compiler_lib.is_file():
                    raise ValueError(f"GCC runtime library not found: {library}")
                shutil.copy2(compiler_lib, runtime / "lib" / library, follow_symlinks=True)
                notice = runtime / "licenses" / package
                notice.mkdir(parents=True, exist_ok=True)
                shutil.copy2(Path("/usr/share/doc") / package / "copyright", notice / "copyright")
        exe_suffix = ".exe" if windows else ""
        inference_name = "mt5_inference.dll" if windows else "libmt5_inference.so"
        shutil.copy2(variants["lightgbm"] / "bin" / ("mt5-inference-cli" + exe_suffix), runtime / "bin")
        qt_spec = importlib.util.spec_from_file_location("qt_runtime", ROOT / "tools/qt_runtime.py")
        qt_module = importlib.util.module_from_spec(qt_spec); qt_spec.loader.exec_module(qt_module)
        qt_module.deploy(qt_root, runtime, run)
        groups = stage_programs(prefix, runtime, windows, lock)
        modules = groups["eas"]
        indicators = groups["indicators"]
        chart_host = runtime / "bin" / ("mt5sim_chart_replay_host.dll" if windows else "mt5sim_chart_replay_host.so")
        if not chart_host.is_file():
            raise ValueError(f"Missing chart replay host: {chart_host}")
        libraries = sorted(p for p in (runtime / ("bin" if windows else "lib")).glob("*.dll" if windows else "*.so*")
                           if p.name not in ("libstdc++.so.6", "libgcc_s.so.1", chart_host.name))
        loadable = modules + indicators + [chart_host] + sorted((runtime / "bin/plugins").rglob("*.dll" if windows else "*.so"))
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
            for plugin in modules + indicators + [chart_host] + sorted((runtime/'bin/plugins').rglob('*.so')):
                check_linux_linkage(plugin, run)
        # Retain third-party redistribution notices next to the binaries.
        for notice in (dep_prefix / "share").glob("*/copyright"):
            destination = runtime / "licenses" / notice.parent.name
            destination.mkdir(parents=True, exist_ok=True)
            shutil.copy2(notice, destination / "copyright")
        for family, variant in variants.items():
            sdk_root = prefix / "native" / family
            if not windows:
                for library in staged[family].parent.glob("*.so*"):
                    check_linux_linkage(library, run)
            stage_native_notices(runtime, sdk_root, family)
        inference_path = staged["lightgbm"]
        mf.write(runtime / "native-backend-provenance.json", provenance)
        if mf.managed_layout(lock):
            (runtime / "marketforge-runtime.layout").write_text(mf.RUNTIME_MARKER + "\n", encoding="utf-8")

        clean = os.environ.copy()
        clean.pop("LD_LIBRARY_PATH", None)
        clean.pop("LD_PRELOAD", None)
        for variable in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH", "QTDIR"):
            clean.pop(variable, None)
        clean.pop("QT_STYLE_OVERRIDE", None)
        clean["QT_QPA_PLATFORM"] = "offscreen"
        if mf.managed_layout(lock):
            managed_user = output / "managed-user"
            clean["MARKETFORGE_HOME"] = str(managed_user)
            clean["MARKETFORGE_INFERENCE_BACKEND"] = "lightgbm"

        if windows:
            system = Path(os.environ["SystemRoot"])
            clean["PATH"] = os.pathsep.join(map(str, [runtime / "bin", system / "System32", system]))
        smoke = output / "smoke-cwd"
        smoke.mkdir()
        run([runtime / "bin" / ("mt5sim-cpp" + exe_suffix), "--help"], cwd=smoke, env=clean)
        run([runtime / "bin" / ("mt5sim-gui" + exe_suffix), "--help"], cwd=smoke, env=clean)
        if mf.managed_layout(lock):
            gui_env = {**clean, "QT_QPA_PLATFORM": "windows" if windows else "offscreen"}
            if windows:
                qt_module.verify_windows_gui(runtime)
            gui_report = run([runtime / "bin" / ("mt5sim-gui" + exe_suffix), "--gui-probe"],
                             cwd=smoke, env=gui_env, capture=True, timeout=60)
            summary["gui_startup"] = qt_module.verify_gui_probe(gui_report, windows)
            for family in mf.INFERENCE_FAMILIES:
                selected_env = {**clean, "MARKETFORGE_INFERENCE_BACKEND": family}
                paths = run([runtime / "bin" / ("mt5sim-cpp" + exe_suffix), "--marketforge-paths"],
                            cwd=smoke, env=selected_env, capture=True)
                mf.verify_managed_paths(runtime, managed_user, paths, family, lock=lock)
                run([runtime / "bin" / ("mt5sim-cpp" + exe_suffix), "ea", "check",
                     runtime / "bin/eas" / ("model_inference_ea.dll" if windows else "model_inference_ea.so")],
                    cwd=smoke, env=selected_env)
            verify_relocated_ea_paths(runtime, output, clean, smoke, windows, run, lock)
        infos = {}
        for family, path in staged.items():
            info = run([runtime / "bin" / ("mt5-inference-cli" + exe_suffix), "--library", path, "--info"],
                       cwd=smoke, env=mf.inference_environment(clean, path, windows), capture=True)
            mf.verify_inference_info(info, family)
            infos[family] = info
        lightgbm_env = mf.inference_environment(clean, inference_path, windows)
        for module in [*modules, *indicators]:
            if windows:
                exports = run(["dumpbin", "/nologo", "/exports", module], capture=True)
                (reports / (module.parent.name + "-" + module.name + ".exports.txt")).write_text(exports, encoding="utf-8")
                if not re.search(r"\bmt5sim_get_program_api\b", exports):
                    raise ValueError(f"Module does not export mt5sim_get_program_api: {module}")
            kind = "indicator" if module.parent.name == "indicators" else "ea"
            run([consumer / ("program-sdk-check" + exe_suffix), module, kind], cwd=smoke, env=clean)
            if kind == "ea":
                run([runtime / "bin" / ("mt5sim-cpp" + exe_suffix), "ea", "check", module, "--library-path", inference_path.parent], cwd=smoke, env=lightgbm_env)
        (reports / "runtime-smoke.json").write_text(json.dumps({"inference": infos,
            "ea_modules": [p.name for p in modules], "indicator_modules": [p.name for p in indicators]}, indent=2), encoding="utf-8")
        run([sys.executable, "-X", "utf8", "-I", ROOT / "tools/verify_cpp_versions.py",
             "--runtime", runtime, "--lock", ROOT / ".marketforge/lock.json",
             "--output", reports / "marketforge-versions.json"], cwd=smoke, env=clean)
        # Real CLI replay through Common's indexed store and the actual EA/DLL.
        fixture_root = output / "integration-data"
        fixture_store = replay_fixture.generate(common_build, fixture_root / "store", reports,
                                                windows=windows, run=run)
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
             cwd=smoke, env=lightgbm_env)
        result = json.loads((native_report / "report.json").read_text(encoding="utf-8"))
        if result.get("status") != "completed" or result.get("metrics", {}).get("trades", 0) <= 0:
            raise ValueError(f"Integration replay did not execute trades: {result}")
        # Verify the independent developer SDK after relocating it.
        sdk = output / "sdk"
        sdk_release.stage(prefix, dep_prefix, runtime, variants, sdk, lock,
                          summary["compilers"]["simulator"], mf, run, windows)
        sdk_release.symbols(runtime, sdk, output / "build", windows, run, lock=lock, mf=mf)
        if windows:
            source_spec = importlib.util.spec_from_file_location("example_sources", ROOT / "tools/example_sources.py")
            example_sources = importlib.util.module_from_spec(source_spec)
            source_spec.loader.exec_module(example_sources)
            example_sources.export(sources, sdk / "example-sources", folders={key: mf.workspace.name(lock, name) for key, name in (("ea", "experts"), ("indicator", "indicators"), ("inference", "inferences"))})
            for folder in (mf.workspace.name(lock, key) for key in ("experts", "indicators")):
                example_sources.configure_program_project(sdk / "example-sources" / folder, sdk)
        relocated = output / "relocated SDK"
        sdk.rename(relocated)
        summary["sdk_verification"] = sdk_release.verify(relocated, output / "sdk-examples", runtime,
            fixture_root, fixture_store, run, clean, windows, mf, compiler_pair=pair)
        if windows:
            # Compile the exported producer projects against the relocated SDK.
            # Keep their original source layout and all producer module targets.
            for folder in (mf.workspace.name(lock, key) for key in ("experts", "indicators")):
                project = relocated / "example-sources" / folder
                build = output / "sdk-examples" / ("producer-" + folder)
                env = {**os.environ, "MARKETFORGE_SDK_ROOT": str(relocated)}
                run(["cmake", "--preset", "windows-msvc-release", "-B", build], cwd=project, env=env)
                run(["cmake", "--build", build, "--config", "Release", "--parallel", "2"], cwd=project, env=env)
        relocated.rename(sdk)
        if windows:
            for family in mf.INFERENCE_FAMILIES:
                target = mf.workspace.path(lock, sdk / "example-sources", "inferences") / family
                shutil.copytree(sdk / "examples", target)
                presets = mf.read(target / "CMakePresets.json")
                for preset in presets["configurePresets"]:
                    preset["cacheVariables"]["MARKETFORGE_INFERENCE_BACKEND"] = family
                mf.write(target / "CMakePresets.json", presets)
                provider = output / "sdk-examples" / ("build-" + family) / "Release" / "example_inference.dll"
                shutil.copy2(provider, target / provider.name)
        if windows:
            for family, path in staged.items():
                mt5 = output / ("mt5-" + family)
                shutil.copytree(path.parent, mt5 / "MQL5/Libraries")
                shutil.copytree(runtime / "licenses" / family, mt5 / "licenses" / family)
                mf.write(mt5 / "native-backend-provenance.json", provenance[family])
        packages = output / "packages"
        packages.mkdir()
        platform = "windows" if windows else "linux"
        for name, family in mf.native_archive_specs(lock, platform):
            folder = output / (name + "-" + family if name == "mt5" else name)
            shutil.copyfile(reports / "sources-resolved.json", folder / "sources-resolved.json")
            shutil.copyfile(ROOT / ".marketforge/lock.json", folder / "suite.lock.json")
            hashes = {p.relative_to(folder).as_posix(): mf.file_sha256(p)
                      for p in folder.rglob("*") if p.is_file()}
            mf.write(folder / "SHA256SUMS.json", hashes)
            archive = shutil.make_archive(str(packages / f"marketforge-{lock['version']}-{name}-{platform}-x64-{family}"), "zip", folder)
            if name == "sdk":summary["sdk_archive_sha256"] = mf.file_sha256(Path(archive))
        summary["success"] = True
    except Exception as exc:
        summary["error"] = repr(exc)
        raise
    finally:
        if os.environ.get("MF_USE_CCACHE") == "1":
            summary["compiler_cache"] = compiler_cache_stats()
        (reports / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("command", choices=("resolve", "build"))
    args = parser.parse_args()
    resolve() if args.command == "resolve" else build()
