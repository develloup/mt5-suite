#!/usr/bin/env python3
"""Build sdists/wheels and verify offline installation in a NEW venv.

Only Python's standard library is needed by this driver. Project code is never
imported by the driver. No editable installs or shared runtime venvs are used.
"""
import argparse
import datetime
import email.parser
import json
import os
from pathlib import Path
import re
import subprocess
import shutil
import tarfile
import sys
import tomllib
import uuid
import venv
import zipfile


def normalize(name):
    return re.sub(r"[-_.]+", "-", name).lower()


def selected_extras(project, profile):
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
                                     "Add its source repository to suite-python.json or correct the obsolete dependency.")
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


def execute(command, *, cwd, log, capture=False):
    with log.open("a", encoding="utf-8") as stream:
        stream.write("\n$ " + repr([str(x) for x in command]) + "\n")
        stream.flush()
        result = subprocess.run([str(x) for x in command], cwd=cwd, env=clean_environment(),
                                stdout=subprocess.PIPE if capture else stream,
                                stderr=stream if capture else subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="strict")
    if result.returncode:
        tail="\n".join(log.read_text(encoding="utf-8", errors="replace").splitlines()[-20:])
        raise RuntimeError(f"Command failed (exit {result.returncode}); inspect {log}\n{tail}")
    return result.stdout if capture else None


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
import sys

names=json.loads(sys.argv[1]); output=Path(sys.argv[2]); rows=[]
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
            row["ok"]=True
        except Exception as exc:
            row.update(ok=False,error=repr(exc))
        rows.append(row)
output.write_text(json.dumps(rows,indent=2),encoding="utf-8")
if not rows: raise RuntimeError("No console scripts found; smoke coverage would be empty")
if any(not row["ok"] for row in rows): raise RuntimeError(f"CLI/import checks failed; see {output}")
'''


def validate(manifest, output, profile):
    output.mkdir(parents=True, exist_ok=False)
    report = {"python": sys.version, "platform": sys.platform, "profile": profile, "success": False}
    log = output / "commands.log"
    try:
        projects = load_projects(manifest)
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
        execute([python, "-X", "utf8", "-I", "-m", "pip", "--isolated", "install", "--upgrade", "pip", "build", "packaging"], cwd=sandbox, log=log)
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

        def install(requirements):
            if requirements:
                execute([python, "-X", "utf8", "-I", "-m", "pip", "--isolated", "install", "--find-links", built_links,
                         "--constraint", pins, *requirements], cwd=sandbox, log=log)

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
            # Includes declared runtime, selected extras and backend requirements.
            # Internal requirements can resolve only to already built, pinned wheels.
            install(plan["install"][project["name"]])
            hook_dependencies(source, "sdist", project["name"])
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
            execute([python, "-X", "utf8", "-I", "-m", "pip", "--isolated", "wheel", "--no-build-isolation", "--no-deps", "--wheel-dir", destination, roots[0]], cwd=sandbox, log=log)
            built = list(destination.glob("*.whl"))
            if len(built) != 1:
                raise ValueError(f"Expected exactly one wheel for {project['name']}")
            wheels.extend(built)
            metadata = check_internal_dependencies(wheels, False)
            pins.write_text("".join(name + "==" + message["Version"] + "\n" for name, (_, message) in metadata.items()), encoding="utf-8")
            shutil.copyfile(built[0], built_links / built[0].name)
            # Check actual wheel requirements/markers before installation too.
            wheel_payload = [{"name": name, "metadata": str(path),
                              "extras": selected_extras(by_name[name], profile)} for name, (path, _) in metadata.items()]
            execute([python, "-X", "utf8", "-I", planner, json.dumps(wheel_payload)], cwd=sandbox, log=log, capture=True)
            print("Installing built package:", project["name"], flush=True)
            extras = selected_extras(project, profile)
            root = project["name"] + ("[" + ",".join(extras) + "]" if extras else "")
            install([root + " @ " + built[0].resolve().as_uri()])
            execute([python, "-X", "utf8", "-I", "-m", "pip", "--isolated", "check"], cwd=sandbox, log=log)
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
        # Resolver/download tools also stay outside the runtime environment.
        resolver = create_venv(output / ".venv-resolver")
        execute([resolver, "-X", "utf8", "-I", "-m", "pip", "--isolated", "install", "--upgrade", "pip"], cwd=sandbox, log=log)
        wheelhouse = output / "wheelhouse"
        wheelhouse.mkdir()
        execute([resolver, "-X", "utf8", "-I", "-m", "pip", "--isolated", "download", "--only-binary=:all:",
                 "--dest", wheelhouse, *requirements], cwd=sandbox, log=log)
        print("Installing offline into a NEW runtime .venv", flush=True)
        runtime = create_venv(output / ".venv")
        offline = [project["name"] + ("[" + ",".join(selected_extras(project, profile)) + "]"
                   if selected_extras(project, profile) else "") for project in projects]
        execute([runtime, "-X", "utf8", "-I", "-m", "pip", "--isolated", "install", "--no-index", "--find-links", wheelhouse,
                 "--report", output / "installation.json", *offline], cwd=sandbox, log=log)
        execute([runtime, "-X", "utf8", "-I", "-m", "pip", "--isolated", "check"], cwd=sandbox, log=log)
        for subcommand, filename in [("inspect", "environment.json"), ("freeze", "installed.txt")]:
            result = execute([runtime, "-X", "utf8", "-I", "-m", "pip", "--isolated", subcommand], cwd=sandbox, log=log, capture=True)
            (output / filename).write_text(result, encoding="utf-8")
        execute([runtime, "-X", "utf8", "-I", "-c", SMOKE, json.dumps([p["name"] for p in projects]), output / "cli-smoke.json"], cwd=sandbox, log=log)
        report["success"] = True
    except Exception as exc:
        report["error"] = str(exc)
        raise
    finally:
        (output / "summary.json").write_text(json.dumps(report, indent=2), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", type=Path, default=Path("suite-python.json"))
    parser.add_argument("--profile", choices=["base", "full"], default="base")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    output = args.output or Path("validation") / (datetime.datetime.now(datetime.UTC).strftime("%Y%m%dT%H%M%S") + "-" + uuid.uuid4().hex[:10])
    validate(args.manifest.resolve(), output.resolve(), args.profile)


if __name__ == "__main__":
    main()
