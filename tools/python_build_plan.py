"""Executed inside the fresh build venv, where packaging is installed."""
import json
import email.parser
import sys
import tomllib
import zipfile
from packaging.markers import default_environment
from packaging.requirements import Requirement
from packaging.utils import canonicalize_name


def active(requirement, extras):
    return requirement.marker is None or any(requirement.marker.evaluate({"extra": extra}) for extra in ["", *extras])


def cpu_torch_contract(wheel, environment=None):
    """Reject GPU dependencies only when pip would install them on this target.

    Run inside the build venv: packaging supplies PEP 508 marker semantics for
    that interpreter/platform. Torch is installed without optional extras.
    The environment override is used only by cross-platform regression tests.
    """
    target = default_environment()
    if environment is not None:
        target.update(environment)
    target["extra"] = ""
    with zipfile.ZipFile(wheel) as archive:
        records = [name for name in archive.namelist() if name.endswith(".dist-info/METADATA")]
        if len(records) != 1:
            raise ValueError(f"Invalid wheel metadata: {wheel}")
        message = email.parser.Parser().parsestr(archive.read(records[0]).decode("utf-8"))
    if canonicalize_name(message["Name"] or "") != "torch":
        raise ValueError("Expected exactly one Torch distribution from the CPU index")
    for text in message.get_all("Requires-Dist", []):
        requirement = Requirement(text)
        name = canonicalize_name(requirement.name)
        if name.startswith(("nvidia-", "cuda-")) and (
                requirement.marker is None or requirement.marker.evaluate(target)):
            raise ValueError("The selected CPU Torch wheel unexpectedly declares active GPU dependencies: " + text)
    return message["Version"]


def plan(projects):
    by_name = {p["name"]: p for p in projects}
    edges = {}
    installs = {}
    for project in projects:
        if project["metadata"].endswith(".whl"):
            with zipfile.ZipFile(project["metadata"]) as archive:
                files = [p for p in archive.namelist() if p.endswith(".dist-info/METADATA")]
                if len(files) != 1:
                    raise ValueError(f"Invalid wheel metadata: {project['metadata']}")
                message = email.parser.Parser().parsestr(archive.read(files[0]).decode("utf-8"))
            metadata = {"project": {"dependencies": message.get_all("Requires-Dist", []),
                        "optional-dependencies": {extra: [] for extra in message.get_all("Provides-Extra", [])}}}
        else:
            with open(project["metadata"], "rb") as stream:
                metadata = tomllib.load(stream)
        contract = metadata["project"]
        if "dependencies" in contract.get("dynamic", []) or "optional-dependencies" in contract.get("dynamic", []):
            raise ValueError(f"{project['name']}: dynamic dependencies require an explicit build plan; static dependency metadata is required here")
        requirements = list(contract.get("dependencies", [])) + list(metadata.get("build-system", {}).get("requires", []))
        optional = contract.get("optional-dependencies", {})
        for extra in project["extras"]:
            if extra not in optional:
                raise ValueError(f"{project['name']}: unknown selected extra {extra}")
            requirements.extend(optional[extra])
        dependencies = set()
        installs[project["name"]] = []
        for text in requirements:
            requirement = Requirement(text)
            if not active(requirement, project["extras"]):
                continue
            dependency = canonicalize_name(requirement.name)
            if dependency.startswith("mt5-") and dependency not in by_name:
                raise ValueError(f"{project['name']} requires internal package '{text}', but no source project exists in suite-python.json. "
                                 "Building/installing other packages cannot supply it. Add the actual Python project or remove an obsolete dependency.")
            if dependency in by_name:
                if requirement.url:
                    raise ValueError(f"{project['name']}: internal direct URL '{text}' bypasses the suite's source selection")
                if dependency != project["name"]:
                    dependencies.add(dependency)
                else:
                    raise ValueError(f"{project['name']}: recursive self dependencies need an explicit extras expansion: {text}")
            installs[project["name"]].append(str(requirement))
        edges[project["name"]] = sorted(dependencies)
    order = []
    remaining = dict(edges)
    while remaining:
        ready = [name for name, deps in remaining.items() if all(dep in order for dep in deps)]
        if not ready:
            raise ValueError("Cyclic internal package dependencies: " + json.dumps(remaining))
        for name in ready:
            order.append(name)
            del remaining[name]
    return {"order": order, "dependencies": edges, "install": installs}


if __name__ == "__main__":
    try:
        if sys.argv[1] == "--cpu-torch":
            print(json.dumps(cpu_torch_contract(sys.argv[2])))
        else:
            print(json.dumps(plan(json.loads(sys.argv[1]))))
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        raise SystemExit(1)
