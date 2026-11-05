#!/usr/bin/env python3
"""Validate and stage P28 PISL/ORSL artifacts for an mt5-suite release.

This additive entry point does not alter the suite's current release process.
It must run after all Python compiler packages have been installed. It validates
both repositories before staging, and verifies their generated artifacts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
import sys
import tempfile


class ReleaseGateError(RuntimeError):
    pass


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _contained(root: Path, rel: str) -> Path:
    value = PurePosixPath(rel)
    if (not rel or value.is_absolute() or "\\" in rel or
            any(part in ("", ".", "..") for part in value.parts) or
            value.as_posix() != rel):
        raise ReleaseGateError(f"invalid manifest relative path: {rel!r}")
    resolved = (root / rel).resolve()
    if not resolved.is_relative_to(root.resolve()):
        raise ReleaseGateError(f"manifest path escapes repository: {rel!r}")
    return resolved


def check_manifest(repo: Path, output: Path, *, language: str, count: int) -> dict:
    filename = output / "dsl-export-manifest.json"
    try:
        manifest = json.loads(filename.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ReleaseGateError(f"invalid or missing manifest: {filename}: {exc}") from exc
    if manifest.get("schema_version") != "1.0" or manifest.get("language") != language:
        raise ReleaseGateError(f"unexpected {language} manifest version or language")
    items = manifest.get("files")
    if not isinstance(items, list) or len(items) != count:
        raise ReleaseGateError(f"{language} manifest requires {count} entries")
    seen: set[str] = set()
    for record in items:
        if not isinstance(record, dict):
            raise ReleaseGateError("manifest entry is not an object")
        src, target = record.get("source"), record.get("target")
        if not isinstance(src, str) or not isinstance(target, str):
            raise ReleaseGateError("missing manifest source/target")
        if target in seen:
            raise ReleaseGateError(f"duplicate output: {target}")
        seen.add(target)
        source_file = _contained(repo, src)
        generated_file = _contained(output, target)
        if not source_file.is_file() or not generated_file.is_file():
            raise ReleaseGateError(f"missing source or generated artifact: {src}, {target}")
        if source_file.suffix != (".pisl" if language == "pisl" else ".orsl") or generated_file.suffix != ".yaml":
            raise ReleaseGateError(f"unexpected file extension: {src}, {target}")
        if record.get("source_sha256") != sha256(source_file):
            raise ReleaseGateError(f"DSL source hash mismatch: {src}")
        if record.get("generated_sha256") != sha256(generated_file):
            raise ReleaseGateError(f"generated artifact hash mismatch: {target}")
        baseline = _contained(repo, target)
        reference_hash = record.get("reference_sha256")
        if not baseline.is_file() or reference_hash != sha256(baseline):
            raise ReleaseGateError(f"reference artifact hash mismatch: {target}")
    actual = {p.relative_to(output).as_posix() for p in output.rglob("*.yaml")}
    if actual != seen:
        raise ReleaseGateError(f"generated YAML files differ from manifest: {sorted(actual ^ seen)}")
    return manifest


def _run(*cmd: str, cwd: Path) -> None:
    print(f"[DSL] {cwd.name}: {' '.join(cmd)}", flush=True)
    subprocess.run(list(cmd), cwd=cwd, check=True)


def release_gate(models_root: Path, orchestrations_root: Path, output: Path) -> dict:
    models_root, orchestrations_root, output = (p.resolve() for p in (models_root, orchestrations_root, output))
    for root, script in ((models_root, "export_pisl.py"), (orchestrations_root, "export_orsl.py")):
        if not (root / "tools" / script).is_file():
            raise ReleaseGateError(f"P28 repository tool missing: {root / 'tools' / script}")
        if not (root / "tools" / "verify_p27.py").is_file():
            raise ReleaseGateError(f"P27 parity tool missing in {root}")
    if output.exists():
        raise ReleaseGateError(f"release output already exists: {output}")
    if any(output == repo or output.is_relative_to(repo) or repo.is_relative_to(output)
           for repo in (models_root, orchestrations_root)):
        raise ReleaseGateError("release output must not overlap source repositories")

    python = sys.executable
    # P28 'check' checks against committed YAML; P27 validates loader semantics
    # and inter-repository references before creating release artifacts.
    _run(python, "tools/export_pisl.py", "check", cwd=models_root)
    _run(python, "tools/export_orsl.py", "check", cwd=orchestrations_root)
    _run(python, "tools/verify_p27.py", cwd=models_root)
    _run(python, "tools/verify_p27.py", "--models-root", str(models_root), cwd=orchestrations_root)

    output.parent.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix=f".{output.name}-", dir=output.parent))
    try:
        model_out, orchestration_out = work / "mt5-models", work / "mt5-orchestrations"
        _run(python, "tools/export_pisl.py", "build", "--output-dir", str(model_out), cwd=models_root)
        _run(python, "tools/export_orsl.py", "build", "--output-dir", str(orchestration_out), cwd=orchestrations_root)
        models = check_manifest(models_root, model_out, language="pisl", count=8)
        orchestrations = check_manifest(orchestrations_root, orchestration_out, language="orsl", count=24)
        summary = {
            "schema_version": "1.0",
            "stage": "mt5-suite-dsl-p29",
            "artifacts": [
                {"repository": "mt5-models", "manifest_sha256": sha256(model_out / "dsl-export-manifest.json"),
                 "configuration_count": len(models["files"])},
                {"repository": "mt5-orchestrations", "manifest_sha256": sha256(orchestration_out / "dsl-export-manifest.json"),
                 "configuration_count": len(orchestrations["files"])},
            ],
        }
        (work / "dsl-release-manifest.json").write_text(
            json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8"
        )
        work.rename(output)
        return summary
    finally:
        if work.exists():
            shutil.rmtree(work)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="P29 MT5 suite DSL release gate")
    p.add_argument("--models-root", type=Path, required=True)
    p.add_argument("--orchestrations-root", type=Path, required=True)
    p.add_argument("--output-dir", type=Path, required=True)
    args = p.parse_args(argv)
    try:
        summary = release_gate(args.models_root, args.orchestrations_root, args.output_dir)
    except (ReleaseGateError, OSError, subprocess.CalledProcessError) as exc:
        print(f"[DSL] P29 release gate failed: {exc}", file=sys.stderr)
        return 1
    print(f"[DSL] P29 release gate OK: {sum(i['configuration_count'] for i in summary['artifacts'])} YAML outputs")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
