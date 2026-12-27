"""Read local Windows Shell Links without activating the Windows shell.

Subset of [MS-SHLLINK] used by NSIS CreateShortCut: ShellLinkHeader,
LinkTargetIDList (skipped), local LinkInfo and StringData. No COM, process
launch, target search, environment expansion or network resolution.
"""
from dataclasses import dataclass
import ntpath
import os
from pathlib import Path
import struct
import uuid


_CLSID = uuid.UUID('00021401-0000-0000-C000-000000000046').bytes_le


@dataclass(frozen=True)
class Shortcut:
    target: str
    arguments: str
    working_directory: str
    icon_path: str
    icon_index: int


def _uint(data, offset, fmt='<I'):
    if offset < 0 or offset + struct.calcsize(fmt) > len(data):
        raise ValueError('truncated Shell Link')
    return struct.unpack_from(fmt, data, offset)[0]


def _terminated(data, offset, minimum, encoding):
    if not minimum <= offset < len(data):
        raise ValueError('invalid LinkInfo string offset')
    width = 2 if encoding == 'utf-16-le' else 1
    for end in range(offset, len(data) - width + 1, width):
        if data[end:end + width] == b'\0' * width:
            return data[offset:end].decode(encoding)
    raise ValueError('unterminated LinkInfo string')


def _local_target(info, ansi):
    header = _uint(info, 4)
    if not (header == 0x1c or 0x24 <= header <= len(info)) or header > len(info):
        raise ValueError('invalid LinkInfo header size')
    if not _uint(info, 8) & 1:
        raise ValueError('LinkInfo does not identify a local target')

    def path(ansi_field, unicode_field):
        offset = _uint(info, unicode_field) if header >= 0x24 else 0
        if offset:
            return _terminated(info, offset, header, 'utf-16-le')
        return _terminated(info, _uint(info, ansi_field), header, ansi)

    base = path(16, 28)
    suffix = path(24, 32)
    if not base or ntpath.splitdrive(suffix)[0]:
        raise ValueError('invalid local LinkInfo path')
    # CommonPathSuffix is appended to LocalBasePath, not an independent
    # absolute path. A full LocalBasePath commonly has an empty suffix.
    return ntpath.join(base, suffix.lstrip('\\/')) if suffix else base


def _absolute_local(path):
    drive, tail = ntpath.splitdrive(path)
    return (len(drive) == 2 and drive[0].isascii() and drive[0].isalpha()
            and drive[1] == ':' and tail.startswith(('\\', '/')) and '\0' not in path)


def parse_shortcut(data, *, ansi_encoding=None):
    """Decode the stored fields; reject unsupported or malformed targets."""
    ansi = ansi_encoding or ('mbcs' if os.name == 'nt' else 'cp1252')
    if len(data) < 0x4c or _uint(data, 0) != 0x4c or data[4:20] != _CLSID:
        raise ValueError('invalid Shell Link header')
    flags = _uint(data, 20)
    icon_index = _uint(data, 56, '<i')
    if flags & (0x100 | 0x1000 | 0x02000000):
        raise ValueError('unsupported Shell Link target resolution flags')
    cursor = 0x4c
    if flags & 1:  # HasLinkTargetIDList
        cursor += 2 + _uint(data, cursor, '<H')
        if cursor > len(data):
            raise ValueError('truncated LinkTargetIDList')
    target = ''
    if flags & 2:  # HasLinkInfo
        size = _uint(data, cursor)
        if size < 0x1c or cursor + size > len(data):
            raise ValueError('invalid LinkInfo size')
        target = _local_target(data[cursor:cursor + size], ansi)
        cursor += size
    encoding = 'utf-16-le' if flags & 0x80 else ansi
    width = 2 if flags & 0x80 else 1
    strings = {}
    for flag, name in ((4, 'name'), (8, 'relative_path'), (16, 'working_directory'),
                       (32, 'arguments'), (64, 'icon_path')):
        if flags & flag:
            count = _uint(data, cursor, '<H')
            cursor += 2
            end = cursor + count * width
            if end > len(data):
                raise ValueError('truncated StringData: ' + name)
            strings[name] = data[cursor:end].decode(encoding)
            if '\0' in strings[name]:
                raise ValueError('embedded NUL in StringData: ' + name)
            cursor = end
    # Installed local targets have LinkInfo. Do not guess a target from the
    # PIDL, tracking data, environment variables or an unverified relative path.
    if not _absolute_local(target):
        raise ValueError('Shell Link has no supported absolute local target')
    return Shortcut(target, strings.get('arguments', ''),
                    strings.get('working_directory', ''), strings.get('icon_path', ''), icon_index)


def read_shortcut(path):
    try:
        return parse_shortcut(Path(path).read_bytes())
    except (OSError, ValueError) as error:
        raise ValueError(f'Cannot read Windows shortcut {path}: {error}') from error


def _same_path(actual, expected):
    if not _absolute_local(actual):
        return False
    if ntpath.normcase(ntpath.normpath(actual)) == ntpath.normcase(ntpath.normpath(str(expected))):
        return True
    # Preserve the previous Windows path comparison for local aliases such
    # as short filenames. No shell is involved.
    return os.name == 'nt' and Path(actual).resolve() == Path(expected).resolve()


def verify_shortcut(path, target, *, working_directory=None, icon=None):
    values = read_shortcut(path)
    if not _same_path(values.target, target) or values.arguments:
        raise ValueError(f'Wrong shortcut target or arguments: {path}; '
                         f'expected target={str(target)!r}, no arguments; '
                         f'actual target={values.target!r}, arguments={values.arguments!r}')
    if working_directory is not None and not _same_path(values.working_directory, working_directory):
        raise ValueError(f'Wrong Simulator shortcut working directory: {path}; '
                         f'expected={str(working_directory)!r}, actual={values.working_directory!r}')
    if icon is not None:
        if (not Path(icon).is_file() or values.icon_index != 0
                or not _same_path(values.icon_path, icon)):
            raise ValueError(f'Wrong Data Manager shortcut icon: {path}; '
                             f'expected={str(icon)!r}, index=0; '
                             f'actual={values.icon_path!r}, index={values.icon_index}')
