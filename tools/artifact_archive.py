"""Portable directory bundles for the RC artifact transport."""
import fnmatch
import os
from pathlib import Path, PurePosixPath
import stat
import tempfile
import zipfile


def pack(root, destination):
    root, destination = Path(root), Path(destination)
    if not root.is_dir() or root.is_symlink():
        raise ValueError('Expected a real directory')
    if destination.resolve().is_relative_to(root.resolve()):
        raise ValueError('Archive must be outside source directory')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=destination.parent, delete=False) as f:
        temporary = Path(f.name)
    try:
        with zipfile.ZipFile(temporary, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(root.rglob('*')):
                if path.is_symlink() or not (path.is_file() or path.is_dir()):
                    raise ValueError(f'Unsupported archive entry: {path}')
                archive.write(path, path.relative_to(root).as_posix())
        os.replace(temporary, destination)
    finally:
        temporary.unlink(missing_ok=True)


def unpack(source, destination):
    destination = Path(destination)
    if destination.exists() or destination.is_symlink():
        raise ValueError('Extraction destination must not exist')
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=destination.parent) as tmp:
        stage = Path(tmp) / 'bundle'
        stage.mkdir()
        with zipfile.ZipFile(source) as archive:
            seen = set()
            for entry in archive.infolist():
                # ZipInfo.filename normalizes backslashes on Windows; validate
                # the original member name before constructing a native path.
                name = entry.orig_filename.rstrip('/')
                parts = name.split('/')
                if (not name or '\x00' in name or any(p in ('', '.', '..') or ':' in p or '\\' in p
                                    or p.endswith(('.', ' ')) for p in parts)
                        or PurePosixPath(name).is_absolute()
                        or stat.S_IFMT(entry.external_attr >> 16) not in (0, stat.S_IFREG, stat.S_IFDIR)):
                    raise ValueError(f'Unsafe archive entry: {entry.orig_filename}')
                key = name.casefold()
                if key in seen:
                    raise ValueError(f'Duplicate archive entry: {name}')
                seen.add(key)
                target = stage.joinpath(*parts)
                if entry.is_dir():
                    target.mkdir(parents=True, exist_ok=True)
                else:
                    target.parent.mkdir(parents=True, exist_ok=True)
                    with archive.open(entry) as src, target.open('xb') as dst:
                        import shutil
                        shutil.copyfileobj(src, dst)
                    if os.name != 'nt':
                        target.chmod((entry.external_attr >> 16) & 0o777 or 0o644)
        os.rename(stage, destination)


def select_assets(index, pattern):
    """Select only names from a caller-supplied trusted digest index."""
    matches = sorted(name for name in index if fnmatch.fnmatchcase(name, pattern))
    if not matches:
        raise ValueError(f'No assets match {pattern}')
    return matches
