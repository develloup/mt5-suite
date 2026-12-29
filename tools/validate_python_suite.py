#!/usr/bin/env python3
"""Build sdists/wheels and verify offline installation in a NEW venv.

Only Python's standard library is needed by this driver. Project code is never
imported by the driver. No editable installs or shared runtime venvs are used.
"""
import argparse
import datetime
import email.parser
import json
import hashlib
import importlib.util
import os
from pathlib import Path
import re
import subprocess
import signal
import threading
import shutil
import tarfile
import tempfile
import sys
import tomllib
import uuid
import venv
import zipfile


def load_tool(name):
    spec = importlib.util.spec_from_file_location(name, Path(__file__).with_name(name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def normalize(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def wheel_digest(path):
    with path.open('rb') as stream:
        return 'sha256:' + hashlib.file_digest(stream, 'sha256').hexdigest()


def reuse_evidence(directory, wheelhouse):
    """Measure byte-identical resolved wheels, not inferred network cache hits."""
    report = json.loads(directory.with_suffix('.json').read_text(encoding='utf-8'))
    offered = report['wheels']
    actual = {p.name: wheel_digest(p) for p in directory.glob('*.whl')}
    if actual != offered:
        raise ValueError('Imported wheel inventory differs from reuse report')
    matched = {}
    for path in wheelhouse.glob('*.whl'):
        if path.name in offered and wheel_digest(path) == offered[path.name]:
            matched[path.name] = offered[path.name]
    return {**report, 'matched_wheels': matched,
            'offered_count': len(offered), 'matched_count': len(matched),
            'matched_bytes': sum((wheelhouse / name).stat().st_size for name in matched)}


def selected_extras(project, profile):
    if project.get("component_profiles"):
        return ["full"] if profile == "full" else []
    return sorted(set(project.get("extras", {}).get(profile, []) +
                      (project.get("windows_extras", {}).get(profile, []) if os.name == "nt" else [])))


def load_projects(manifest):
    projects = []
    names = set()
    for entry in json.loads(manifest.read_text(encoding="utf-8"))["projects"]:
        source = (manifest.parent / entry["path"]).resolve()
        metadata_path = source / "pyproject.toml"
        if not metadata_path.is_file():
            raise ValueError(f"Missing project metadata: {metadata_path}")
        metadata = tomllib.loads(metadata_path.read_text(encoding="utf-8"))
        name = metadata.get("project", {}).get("name")
        if not name:
            raise ValueError(f"Missing [project].name: {metadata_path}")
        name = normalize(name)
        if name in names:
            raise ValueError(f"Duplicate suite distribution: {name}")
        names.add(name)
        projects.append({**entry, "source": source, "name": name})
    if not projects:
        raise ValueError("No Python projects selected")
    return projects


def check_internal_dependencies(wheels, validate_internal=True):
    metadata = {}
    for wheel in wheels:
        with zipfile.ZipFile(wheel) as archive:
            records = [x for x in archive.namelist() if x.endswith(".dist-info/METADATA")]
            if len(records) != 1:
                raise ValueError(f"Invalid wheel metadata: {wheel}")
            message = email.parser.Parser().parsestr(archive.read(records[0]).decode("utf-8"))
        name = normalize(message["Name"])
        if name in metadata:
            raise ValueError(f"Duplicate wheel for {name}")
        metadata[name] = (wheel, message)
    for name, (_, message) in metadata.items():
        for requirement in message.get_all("Requires-Dist", []):
            match = re.match(r"\s*([A-Za-z0-9][A-Za-z0-9._-]*)", requirement)
            if match:
                dependency = normalize(match[1])
                # Never substitute an absent internal project with an arbitrary
                # same-named package from the public package index.
                if validate_internal and dependency.startswith("mt5-") and dependency not in metadata:
                    raise ValueError(f"{name} requires internal package '{requirement}', but no suite wheel exists. "
                                     "Add its source repository to suite.json or correct the obsolete dependency.")
    return metadata


def clean_environment():
    environment = os.environ.copy()
    for name in list(environment):
        if name.startswith(("PIP_", "PYTHON")) or name in {"VIRTUAL_ENV", "CONDA_PREFIX"}:
            environment.pop(name, None)
    environment["PYTHONNOUSERSITE"] = "1"
    # Supports non-isolated descendants (e.g. generated CLI launchers).
    # Our direct Python children also require -X utf8: -I ignores PYTHON*.
    environment["PYTHONUTF8"] = "1"
    return environment


def console_write(text):
    # The Actions parent can still use cp1252 even when the child runs UTF-8.
    # Preserve exact Unicode in the log; escape only unsupported console chars.
    encoding=getattr(sys.stdout,'encoding',None)
    if encoding:text=text.encode(encoding,errors='backslashreplace').decode(encoding)
    sys.stdout.write(text);sys.stdout.flush()


def stop_process(process):
    """Terminate the command tree before deleting its private temporary files."""
    if os.name == 'nt':
        subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=15)
    else:
        try:os.killpg(process.pid,signal.SIGKILL)
        except ProcessLookupError:pass
    process.wait(timeout=15)


def execute(command, *, cwd, log, capture=False, timeout=1200, extra_environment=None):
    with tempfile.TemporaryDirectory(prefix="process-", dir=log.parent) as temporary, log.open("a", encoding="utf-8") as stream:
        description=repr([str(x) for x in command])
        stream.write("\n$ " + description + "\n");stream.flush()
        console_write("$ "+description+"\n")
        environment = clean_environment()
        if extra_environment:
            environment = {k: v for k, v in environment.items()
                           if not k.upper().startswith(("MT5_", "MARKETFORGE_", "NODE_", "NPM_", "PYTEST_"))
                           and k.upper() not in ("QT_PLUGIN_PATH", "QT_QPA_PLATFORM_PLUGIN_PATH")}
            environment.update(extra_environment)
        environment.update(TMPDIR=temporary, TEMP=temporary, TMP=temporary)
        options=({'creationflags':subprocess.CREATE_NEW_PROCESS_GROUP} if os.name=='nt' else {'start_new_session':True})
        with subprocess.Popen([str(x) for x in command],cwd=cwd,env=environment,
                stdout=subprocess.PIPE,stderr=stream if capture else subprocess.STDOUT,
                text=True,encoding='utf-8',errors='strict',**options) as process:
            reader=None;failures=[]
            try:
                if capture:
                    stdout,_=process.communicate(timeout=timeout)
                else:
                    def forward():
                        try:
                            for line in process.stdout:
                                stream.write(line);stream.flush()
                                console_write(line)
                        except BaseException as exc:failures.append(exc)
                    reader=threading.Thread(target=forward,daemon=True);reader.start()
                    process.wait(timeout=timeout);reader.join(timeout=5)
                    if reader.is_alive():raise RuntimeError('Command left an open output pipe')
                    if failures:raise failures[0]
                    stdout=None
            except BaseException as exc:
                stop_process(process)
                if reader:reader.join(timeout=5)
                if isinstance(exc,subprocess.TimeoutExpired):
                    message=f'Command timed out after {timeout}s; inspect {log}: {description}'
                    stream.write('\n'+message+'\n');stream.flush()
                    raise RuntimeError(message) from exc
                raise
            returncode=process.returncode
    if returncode:
        tail="\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-20:])
        raise RuntimeError(f"Command failed (exit {returncode}); inspect {log}\n{tail}")
    return stdout if capture else None


def discard(output, path):
    """Only remove this run's generated directories, never checkouts/global caches."""
    if not path.exists():
        return
    if path.is_symlink() or not path.resolve().is_relative_to(output.resolve()) or path.resolve() == output.resolve():
        raise ValueError(f"Refusing cleanup outside the run directory: {path}")
    shutil.rmtree(path)


def disk_report(output, stage):
    usage = shutil.disk_usage(output)
    target = output / "disk-usage.json"
    rows = json.loads(target.read_text(encoding="utf-8")) if target.exists() else []
    rows.append({"stage": stage, "total": usage.total, "used": usage.used, "free": usage.free})
    target.write_text(json.dumps(rows, indent=2), encoding="utf-8")
    print(f"Disk [{stage}]: {usage.free / 1024**3:.2f} GiB free", flush=True)


def torch_requirements(plan):
    # The planner already evaluated markers for this platform/profile. Remove
    # them for the direct CPU-index request (especially extra == ... markers).
    requirements = sorted({text.split(";", 1)[0].strip() for entries in plan["install"].values() for text in entries
                           if re.match(r"torch(?=[\s\[<>=!~@;]|$)", text, re.IGNORECASE)})
    if any("@" in text for text in requirements):
        raise ValueError("CPU Torch policy cannot override a declared direct Torch URL; correct the source requirement or select torch.variant=pypi")
    return requirements


def create_venv(directory):
    # No clear=True: refuse accidental reuse or deletion of an existing venv.
    if directory.exists():
        raise ValueError(f"Refusing to reuse existing venv: {directory}")
    venv.EnvBuilder(with_pip=True, system_site_packages=False).create(directory)
    return directory / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


SMOKE = r'''
import importlib.metadata as metadata
import json
from pathlib import Path
import site
import subprocess
import signal
import threading
import sys

names=json.loads(sys.argv[1]); output=Path(sys.argv[2]); rows=[]
expected=json.loads(sys.argv[3]) if len(sys.argv)>3 else None
assert sys.prefix!=sys.base_prefix, "Runtime is not a venv"
assert not site.ENABLE_USER_SITE, "User site packages must be disabled"
prefix=Path(sys.prefix).resolve()
for name in names:
    distribution=metadata.distribution(name)
    location=Path(distribution.locate_file("")).resolve()
    if not location.is_relative_to(prefix):
        raise RuntimeError(f"{name} was not installed in the runtime venv: {location}")
    for ep in distribution.entry_points:
        if ep.group!="console_scripts": continue
        row={"distribution":name,"entry_point":ep.name}
        try:
            ep.load()
            launcher=Path(sys.executable).parent/(ep.name+(".exe" if sys.platform=="win32" else ""))
            if not launcher.is_file(): raise RuntimeError(f"Missing launcher: {launcher}")
            completed=subprocess.run([str(launcher),"--help"],capture_output=True,text=True,encoding="utf-8",errors="strict",timeout=120)
            row.update(returncode=completed.returncode,stdout=completed.stdout,stderr=completed.stderr)
            if completed.returncode: raise RuntimeError(f"--help exited {completed.returncode}")
            if expected:
                if distribution.version!=expected["python_version"]: raise RuntimeError("Incorrect distribution version")
                version=subprocess.run([str(launcher),"--version"],capture_output=True,text=True,encoding="utf-8",errors="strict",timeout=120)
                if version.returncode or version.stdout.strip()!=expected["version"]: raise RuntimeError("Incorrect CLI Suite version: "+version.stdout)
                row["suite_version"]=version.stdout.strip()
            row["ok"]=True
        except Exception as exc:
            row.update(ok=False,error=repr(exc))
        rows.append(row)
output.write_text(json.dumps(rows,indent=2),encoding="utf-8")
if not rows: raise RuntimeError("No console scripts found; smoke coverage would be empty")
if any(not row["ok"] for row in rows): raise RuntimeError(f"CLI/import checks failed; see {output}")
if expected: (output.parent/"marketforge-versions.json").write_text(json.dumps({**expected,"entry_points":rows},indent=2),encoding="utf-8")
'''


def validate(manifest, output, profile, keep_environments=False, keep_wheelhouse=False, reuse_wheelhouse=None):
    output.mkdir(parents=True, exist_ok=False)
    report = {"python": sys.version, "platform": sys.platform, "profile": profile, "success": False}
    log = output / "commands.log"
    try:
        disk_report(output, "start")
        projects = load_projects(manifest)
        configuration = json.loads(manifest.read_text(encoding="utf-8"))
        torch_policy = configuration.get("torch", {}).get("variant", "cpu")
        if torch_policy not in {"cpu", "pypi"}:
            raise ValueError("torch.variant must be cpu or pypi")
        report["sources"] = []
        dist = output / "dist"
        dist.mkdir()
        # Runtime cwd is outside every checkout. It stays separate from the
        # build processes and contains neither src/ nor pytest configuration.
        sandbox = output / "runtime-cwd"
        sandbox.mkdir()
        # One fresh cumulative BUILD environment: predecessors are installed
        # before any dependent backend is invoked. Runtime remains separate.
        python = create_venv(output / ".venv-build")
        execute([python, "-X", "utf8", "-I", "-m", "pip", "--isolated", "--no-cache-dir", "install", "--upgrade", "pip", "build", "packaging"], cwd=sandbox, log=log)
        planner = Path(__file__).with_name("python_build_plan.py").resolve()
        payload = [{"name": p["name"], "metadata": str(p["source"] / "pyproject.toml"),
                    "extras": selected_extras(p, profile)} for p in projects]
        plan = json.loads(execute([python, "-X", "utf8", "-I", planner, json.dumps(payload)], cwd=sandbox, log=log, capture=True))
        (output / "build-plan.json").write_text(json.dumps(plan, indent=2), encoding="utf-8")
        by_name = {p["name"]: p for p in projects}
        projects = [by_name[name] for name in plan["order"]]
        print("Build/install order:", " -> ".join(plan["order"]), flush=True)
        built_links = output / "built-wheels"
        built_links.mkdir()
        pins = output / "internal-constraints.txt"
        pins.write_text("", encoding="utf-8")
        wheels = []
        cpu_wheel = None
        cpu_constraints = output / "torch-constraints.txt"
        cpu_constraints.write_text("", encoding="utf-8")
        external_pins = output / "external-constraints.txt"
        cell = "marketforge-python-" + configuration.get("runners", {}).get(sys.platform, sys.platform) + "-" + str(sys.version_info.major) + "." + str(sys.version_info.minor) + "-" + profile
        locked = configuration.get("dependency_locks", {}).get(cell, {})
        lines = []
        for name, version in sorted(locked.items()):
            if normalize(name) in by_name or normalize(name) == "pip": continue
            if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._+!-]*", version):
                raise ValueError("Invalid Python dependency lock")
            lines.append(name + "==" + version + "\n")
        external_pins.write_text("".join(lines), encoding="utf-8")
        requested_torch = torch_requirements(plan) if torch_policy == "cpu" else []
        if requested_torch:
            cpu_directory = output / "cpu-wheels"
            cpu_directory.mkdir()
            print("Resolving CPU-only Torch from the official PyTorch CPU index", flush=True)
            execute([python, "-X", "utf8", "-I", "-m", "pip", "--isolated", "--no-cache-dir", "download",
                     "--only-binary=:all:", "--no-deps", "--index-url", "https://download.pytorch.org/whl/cpu",
                     "--dest", cpu_directory, "--constraint", external_pins, *requested_torch], cwd=sandbox, log=log)
            candidates = list(cpu_directory.glob("*.whl"))
            if len(candidates) != 1:
                raise ValueError("Expected one compatible CPU Torch wheel")
            cpu_wheel = candidates[0]
            version = json.loads(execute([python, "-X", "utf8", "-I", planner, "--cpu-torch", cpu_wheel],
                                         cwd=sandbox, log=log, capture=True))
            # A direct constraint fixes both the version AND the wheel source.
            # Other dependencies still use the normal index and keep their
            # original Torch version restrictions; pip checks compatibility.
            cpu_constraints.write_text("torch @ " + cpu_wheel.resolve().as_uri() + "\n", encoding="utf-8")
            report["torch"] = {"variant": "cpu", "version": version,
                               "index": "https://download.pytorch.org/whl/cpu", "wheel": cpu_wheel.name}
        else:
            report["torch"] = {"variant": torch_policy, "explicit_cpu_wheel": False}

        def install(requirements):
            if requirements:
                execute([python, "-X", "utf8", "-I", "-m", "pip", "--isolated", "--no-cache-dir", "install", "--find-links", built_links,
                         "--constraint", pins, "--constraint", cpu_constraints, "--constraint", external_pins,
                         *requirements], cwd=sandbox, log=log)

        def hook_dependencies(source, kind, name):
            path = output / (name + "-" + kind + "-build-requires.json")
            execute([python, "-X", "utf8", "-I", "-c",
                     "import json,sys; from pathlib import Path; from build import ProjectBuilder; "
                     "Path(sys.argv[3]).write_text(json.dumps(sorted(ProjectBuilder(sys.argv[1]).get_requires_for_build(sys.argv[2]))),encoding='utf-8')",
                     source, kind, path], cwd=sandbox, log=log)
            requirements = json.loads(path.read_text(encoding="utf-8"))
            # Also validate dynamic backend requirements, so they cannot fetch
            # an unbuilt/internal package from an unrelated public index.
            contract = output / (name + "-" + kind + "-hook.toml")
            contract.write_text('[project]\nname="hook"\ndependencies=' + json.dumps(requirements) + '\n', encoding="utf-8")
            hook_payload = [{"name": p["name"], "metadata": str(p["source"] / "pyproject.toml"),
                             "extras": selected_extras(p, profile)} for p in projects]
            hook_payload.append({"name": "hook", "metadata": str(contract), "extras": []})
            hook_plan = json.loads(execute([python, "-X", "utf8", "-I", planner, json.dumps(hook_payload)], cwd=sandbox, log=log, capture=True))
            built_names = {normalize(message["Name"]) for _, message in check_internal_dependencies(wheels, False).values()}
            unavailable = set(hook_plan["dependencies"]["hook"]) - built_names
            if unavailable:
                raise ValueError(f"{name}: {kind} backend requires unbuilt internal packages {sorted(unavailable)}; declare them in build-system.requires")
            install(requirements)

        for project in projects:
            print("Building release package:", project["name"], flush=True)
            source = project["source"]
            revision = subprocess.run(["git", "-C", str(source), "rev-parse", "HEAD"],
                                      capture_output=True, text=True)
            report["sources"].append({"name": project["name"], "path": str(source),
                                      "commit": revision.stdout.strip() if not revision.returncode else None})
            print("Resolving/installing build inputs for:", project["name"], flush=True)
            # Includes declared runtime, selected extras and backend requirements.
            # Internal requirements can resolve only to already built, pinned wheels.
            install(plan["install"][project["name"]])
            print("Checking sdist build hooks:", project["name"], flush=True)
            hook_dependencies(source, "sdist", project["name"])
            print("Building sdist:", project["name"], flush=True)
            destination = dist / project["name"]
            execute([python, "-X", "utf8", "-I", "-m", "build", "--no-isolation", "--sdist", "--outdir", destination, source], cwd=sandbox, log=log)
            sdists = list(destination.glob("*.tar.gz"))
            if len(sdists) != 1:
                raise ValueError(f"Expected exactly one sdist for {project['name']}")
            # The wheel is still built from release source, not the checkout.
            unpacked = output / ("sdist-" + project["name"])
            unpacked.mkdir()
            with tarfile.open(sdists[0]) as archive:
                archive.extractall(unpacked, filter="data")
            roots = list(unpacked.iterdir())
            if len(roots) != 1 or not (roots[0] / "pyproject.toml").is_file():
                raise ValueError(f"Invalid sdist layout: {sdists[0]}")
            sdist_metadata = tomllib.loads((roots[0] / "pyproject.toml").read_text(encoding="utf-8"))
            install(sdist_metadata.get("build-system", {}).get("requires", []))
            hook_dependencies(roots[0], "wheel", project["name"])
            execute([python, "-X", "utf8", "-I", "-m", "pip", "--isolated", "--no-cache-dir", "wheel", "--no-build-isolation", "--no-deps", "--wheel-dir", destination, roots[0]], cwd=sandbox, log=log)
            built = list(destination.glob("*.whl"))
            if len(built) != 1:
                raise ValueError(f"Expected exactly one wheel for {project['name']}")
            wheels.extend(built)
            metadata = check_internal_dependencies(wheels, False)
            pins.write_text("".join(name + "==" + message["Version"] + "\n" for name, (_, message) in metadata.items()), encoding="utf-8")
            try:
                os.link(built[0], built_links / built[0].name)
            except OSError:
                shutil.copyfile(built[0], built_links / built[0].name)
            # Check actual wheel requirements/markers before installation too.
            wheel_payload = [{"name": name, "metadata": str(path),
                              "extras": selected_extras(by_name[name], profile)} for name, (path, _) in metadata.items()]
            execute([python, "-X", "utf8", "-I", planner, json.dumps(wheel_payload)], cwd=sandbox, log=log, capture=True)
            print("Installing built package:", project["name"], flush=True)
            extras = selected_extras(project, profile)
            root = project["name"] + ("[" + ",".join(extras) + "]" if extras else "")
            install([root + " @ " + built[0].resolve().as_uri()])
            execute([python, "-X", "utf8", "-I", "-m", "pip", "--isolated", "--no-cache-dir", "check"], cwd=sandbox, log=log)
            discard(output, unpacked)
            disk_report(output, "installed-" + project["name"])
        metadata = check_internal_dependencies(wheels, False)
        requirements = []
        for project in projects:
            extras = selected_extras(project, profile)
            _, wheel_metadata = metadata[project["name"]]
            supported = set(wheel_metadata.get_all("Provides-Extra", []))
            if set(extras) - supported:
                raise ValueError(f"Unknown extras for {project['name']}: {set(extras)-supported}")
            name = project["name"] + ("[" + ",".join(extras) + "]" if extras else "")
            requirements.append(name + " @ " + metadata[project["name"]][0].resolve().as_uri())
        if profile == "base" and "component_tests" in configuration:
            report["component_tests"] = load_tool("component_qualification").run_python_tests(
                configuration, projects, metadata, install, execute, python, output, log,
                load_tool("component_test_evidence"), load_tool("node_runtime"))
        # All prerequisite imports/builds are complete. Release the large ML
        # environment BEFORE downloading a second copy of its dependencies.
        if not keep_environments:
            discard(output, output / ".venv-build")
        discard(output, built_links)
        disk_report(output, "build-released")
        # Resolution/download only needs pip: use the still-empty runtime venv,
        # without installing build tools or application packages into it first.
        runtime = create_venv(output / ".venv")
        resolver = runtime
        execute([resolver, "-X", "utf8", "-I", "-m", "pip", "--isolated", "--no-cache-dir", "install", "--upgrade", "pip"], cwd=sandbox, log=log)
        wheelhouse = output / "wheelhouse"
        wheelhouse.mkdir()
        reuse_links = []
        if reuse_wheelhouse is not None:
            reuse_links = ["--find-links", reuse_wheelhouse]
        execute([resolver, "-X", "utf8", "-I", "-m", "pip", "--isolated", "--no-cache-dir", "download", "--only-binary=:all:",
                 "--dest", wheelhouse, "--constraint", cpu_constraints, "--constraint", external_pins,
                 *reuse_links, *requirements], cwd=sandbox, log=log)
        if reuse_wheelhouse is not None:
            report["cross_rc_reuse"] = reuse_evidence(reuse_wheelhouse, wheelhouse)
            (output / "reuse-wheels.json").write_text(json.dumps(report["cross_rc_reuse"], indent=2), encoding="utf-8")
        if cpu_wheel:
            discard(output, output / "cpu-wheels")
        disk_report(output, "wheelhouse-ready")
        print("Installing offline into the NEW runtime .venv (pip only so far)", flush=True)
        offline = [project["name"] + ("[" + ",".join(selected_extras(project, profile)) + "]"
                   if selected_extras(project, profile) else "") for project in projects]
        execute([runtime, "-X", "utf8", "-I", "-m", "pip", "--isolated", "--no-cache-dir", "install", "--no-index", "--find-links", wheelhouse,
                 "--report", output / "installation.json", *offline], cwd=sandbox, log=log)
        if not keep_wheelhouse:
            discard(output, wheelhouse)
        disk_report(output, "runtime-installed")
        execute([runtime, "-X", "utf8", "-I", "-m", "pip", "--isolated", "--no-cache-dir", "check"], cwd=sandbox, log=log)
        for subcommand, filename in [("inspect", "environment.json"), ("freeze", "installed.txt")]:
            result = execute([runtime, "-X", "utf8", "-I", "-m", "pip", "--isolated", "--no-cache-dir", subcommand], cwd=sandbox, log=log, capture=True)
            (output / filename).write_text(result, encoding="utf-8")
        smoke = [runtime, "-X", "utf8", "-I", "-c", SMOKE, json.dumps([p["name"] for p in projects]), output / "cli-smoke.json"]
        if configuration.get("suite_version"):
            smoke.append(json.dumps({"version": configuration["suite_version"], "python_version": configuration["expected_python_version"],
                                     "lock_digest": configuration["lock_digest"]}))
        execute(smoke, cwd=sandbox, log=log)
        report["success"] = True
    except Exception as exc:
        report["error"] = str(exc)
        raise
    finally:
        # Keep source distributions, own wheels and diagnostics; the workflow
        # does not publish environments or third-party wheelhouses.
        primary_error = sys.exc_info()[0] is not None
        cleanup_failure = None
        try:
            for unpacked in output.glob("sdist-*"):
                if unpacked.is_dir():
                    discard(output, unpacked)
            if not keep_environments:
                discard(output, output / ".venv-build")
                discard(output, output / ".venv")
            if not keep_wheelhouse:
                discard(output, output / "wheelhouse")
            discard(output, output / "cpu-wheels")
            discard(output, output / "built-wheels")
            disk_report(output, "finished")
        except (OSError, ValueError) as cleanup_error:
            report["cleanup_error"] = str(cleanup_error)
            report["success"] = False
            cleanup_failure = cleanup_error
        (output / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
        if cleanup_failure is not None and not primary_error:
            raise cleanup_failure


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path(".marketforge/python.json"))
    parser.add_argument("--profile", choices=["base", "full"], default="base")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--keep-environments", action="store_true", help="Keep build/runtime venvs for local diagnosis (uses more disk)")
    parser.add_argument("--keep-wheelhouse", action="store_true", help="Keep third-party wheels for packaging/offline reuse")
    parser.add_argument("--reuse-wheelhouse", type=Path)
    args = parser.parse_args()
    output = args.output or Path("validation") / (datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:10])
    validate(args.manifest.resolve(), output.resolve(), args.profile, args.keep_environments, args.keep_wheelhouse,
             args.reuse_wheelhouse.resolve() if args.reuse_wheelhouse else None)


if __name__ == "__main__":
    main()
