#!/usr/bin/env python3
"""Validate and reproducibly package the P29 staged DSL configuration bundle."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import stat
import sys
import zipfile


class PackagingError(ValueError):
    pass


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _load(path: Path) -> dict:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise PackagingError(f"invalid or missing JSON: {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise PackagingError(f"manifest is not an object: {path}")
    return value


def _relative(name: object) -> str:
    if not isinstance(name, str) or not name or "\\" in name or ":" in name:
        raise PackagingError(f"invalid path: {name!r}")
    p = PurePosixPath(name)
    if p.is_absolute() or any(part in {".", ".."} for part in name.split("/")) or p.as_posix() != name:
        raise PackagingError(f"unsafe path: {name!r}")
    return name


def _actual_files(stage: Path) -> dict[str, Path]:
    result = {}
    for path in stage.rglob("*"):
        if path.is_symlink():
            raise PackagingError(f"symlink in staged release: {path}")
        if path.is_file():
            if not path.resolve().is_relative_to(stage.resolve()):
                raise PackagingError(f"path outside staged release: {path}")
            result[path.relative_to(stage).as_posix()] = path
    return result


def package_release(stage: Path, archive: Path) -> str:
    stage, archive = stage.resolve(), archive.absolute()
    if not stage.is_dir():
        raise PackagingError(f"missing stage directory: {stage}")
    if archive.exists():
        raise PackagingError(f"refusing to overwrite archive: {archive}")
    if archive.is_relative_to(stage):
        raise PackagingError("archive must be outside staged source directory")
    summary = _load(stage / "dsl-release-manifest.json")
    if summary.get("schema_version") != "1.0" or summary.get("stage") != "mt5-suite-dsl-p29":
        raise PackagingError("unknown release-manifest schema")
    wanted = {"dsl-release-manifest.json"}
    expected = (("mt5-models", "pisl", 8), ("mt5-orchestrations", "orsl", 24))
    artifacts = summary.get("artifacts")
    if not isinstance(artifacts, list) or len(artifacts) != 2:
        raise PackagingError("expected exactly two DSL repository manifests")
    if {row.get("repository") for row in artifacts if isinstance(row, dict)} != {x[0] for x in expected}:
        raise PackagingError("unexpected DSL repository identities")
    rows_by_repo = {row["repository"]: row for row in artifacts}
    for repo, language, count in expected:
        entry = rows_by_repo[repo]
        if entry.get("configuration_count") != count:
            raise PackagingError(f"invalid {repo} configuration count")
        manifest_rel = f"{repo}/dsl-export-manifest.json"
        manifest_path = stage / manifest_rel
        if not manifest_path.is_file() or digest(manifest_path.read_bytes()) != entry.get("manifest_sha256"):
            raise PackagingError(f"incorrect manifest SHA256 for {repo}")
        wanted.add(manifest_rel)
        manifest = _load(manifest_path)
        if manifest.get("schema_version") != "1.0" or manifest.get("language") != language:
            raise PackagingError(f"invalid export schema/language for {repo}")
        records = manifest.get("files")
        if not isinstance(records, list) or len(records) != count:
            raise PackagingError(f"invalid export count for {repo}")
        seen = set()
        for record in records:
            if not isinstance(record, dict):
                raise PackagingError("non-object export entry")
            target = _relative(record.get("target"))
            if target in seen or not target.endswith(".yaml"):
                raise PackagingError(f"duplicate or invalid export: {target}")
            seen.add(target)
            rel = f"{repo}/{target}"
            path = stage / rel
            if not path.is_file() or path.is_symlink() or digest(path.read_bytes()) != record.get("generated_sha256"):
                raise PackagingError(f"incorrect YAML hash for {rel}")
            wanted.add(rel)
    actual = _actual_files(stage)
    if set(actual) != wanted:
        raise PackagingError(f"staged file set differs: {sorted(set(actual) ^ wanted)}")
    archive.parent.mkdir(parents=True, exist_ok=True)
    try:
        with zipfile.ZipFile(archive, "x", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for name in sorted(wanted):
                entry = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
                entry.compress_type = zipfile.ZIP_DEFLATED
                entry.external_attr = (stat.S_IFREG | 0o644) << 16
                z.writestr(entry, actual[name].read_bytes(), compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    except BaseException:
        archive.unlink(missing_ok=True)
        raise
    return digest(archive.read_bytes())




def verify_archive(archive: Path) -> dict:
    """Verify the complete published ZIP, not merely its outer SHA-256.

    This is intentionally independent of the staged-directory verifier: the
    collector and stable promotion only have the downloaded release archive.
    """
    archive = Path(archive)
    try:
        with zipfile.ZipFile(archive, 'r') as z:
            members = z.infolist()
            names = [member.filename for member in members]
            if len(names) != 35 or len(names) != len(set(names)) or names != sorted(names):
                raise PackagingError('DSL ZIP must contain 35 unique, sorted files')
            for member in members:
                _relative(member.filename)
                if member.is_dir() or stat.S_IFMT(member.external_attr >> 16) == stat.S_IFLNK:
                    raise PackagingError('DSL ZIP contains a non-regular entry')
                if member.file_size > 16 * 1024 * 1024:
                    raise PackagingError('DSL ZIP entry exceeds size limit')
            if sum(m.file_size for m in members) > 64 * 1024 * 1024:
                raise PackagingError('DSL ZIP exceeds expanded size limit')
            payload = {name: z.read(name) for name in names}
    except (OSError, zipfile.BadZipFile, RuntimeError, EOFError) as exc:
        raise PackagingError(f'invalid DSL release ZIP: {exc}') from exc

    def document(name: str) -> dict:
        try:
            value = json.loads(payload[name].decode('utf-8'))
        except (KeyError, UnicodeError, ValueError) as exc:
            raise PackagingError(f'invalid ZIP manifest: {name}') from exc
        if not isinstance(value, dict):
            raise PackagingError(f'ZIP manifest is not an object: {name}')
        return value

    summary = document('dsl-release-manifest.json')
    if summary.get('schema_version') != '1.0' or summary.get('stage') != 'mt5-suite-dsl-p29':
        raise PackagingError('invalid DSL release manifest schema')
    records = summary.get('artifacts')
    if not isinstance(records, list) or len(records) != 2 or any(not isinstance(x, dict) for x in records):
        raise PackagingError('invalid DSL repository inventory')
    by_repo = {x.get('repository'): x for x in records}
    expected = {'mt5-models': ('pisl', 8), 'mt5-orchestrations': ('orsl', 24)}
    if set(by_repo) != set(expected):
        raise PackagingError('invalid DSL repository identities')
    wanted = {'dsl-release-manifest.json'}
    for repo, (language, count) in expected.items():
        name = f'{repo}/dsl-export-manifest.json'
        if name not in payload or digest(payload[name]) != by_repo[repo].get('manifest_sha256'):
            raise PackagingError(f'wrong DSL manifest hash: {repo}')
        wanted.add(name)
        if by_repo[repo].get('configuration_count') != count:
            raise PackagingError(f'wrong DSL configuration count: {repo}')
        manifest = document(name)
        if manifest.get('schema_version') != '1.0' or manifest.get('language') != language:
            raise PackagingError(f'wrong DSL export schema: {repo}')
        files = manifest.get('files')
        if not isinstance(files, list) or len(files) != count:
            raise PackagingError(f'wrong DSL export file count: {repo}')
        for row in files:
            if not isinstance(row, dict):
                raise PackagingError('invalid DSL export entry')
            target = _relative(row.get('target'))
            if not target.endswith('.yaml'):
                raise PackagingError(f'non-YAML DSL artifact: {target}')
            filename = f'{repo}/{target}'
            if filename in wanted or filename not in payload or digest(payload[filename]) != row.get('generated_sha256'):
                raise PackagingError(f'wrong DSL YAML hash or duplicate: {filename}')
            wanted.add(filename)
    if set(payload) != wanted:
        raise PackagingError(f'unknown/missing DSL ZIP entries: {sorted(set(payload) ^ wanted)}')
    return {'configuration_count': 32, 'files': len(wanted), 'sha256': digest(archive.read_bytes())}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--stage-dir", required=True, type=Path)
    parser.add_argument("--archive", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        hash_value = package_release(args.stage_dir, args.archive)
    except (PackagingError, OSError) as exc:
        print(f"DSL packaging failed: {exc}", file=sys.stderr)
        return 1
    print(f"DSL archive OK: {args.archive} sha256={hash_value}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
