"""Shell Link structure and read-only installed shortcut verification."""
import struct
import subprocess
import sys
import tempfile
import unittest
import uuid
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'tools'))
from windows_shortcut import parse_shortcut, verify_shortcut


TARGET = r'C:\Suite ü\bin\mt5sim-gui.exe'
WORKDIR = r'C:\Suite ü\bin'
ICON = r'C:\Suite ü\share\icons\data,manager.ico'


def shell_link(target=TARGET, *, suffix='', unicode=True, idlist=True,
               working_directory=WORKDIR, arguments='', icon=ICON, icon_index=0,
               link_info=True, extra_flags=0, relative_path=r'..\bin\mt5sim-gui.exe'):
    """Independent [MS-SHLLINK] fixture with optional ordered StringData."""
    fields = ((4, 'MarketForge \U0001f680' if unicode else 'MarketForge'), (8, relative_path),
              (16, working_directory), (32, arguments), (64, icon))
    flags = (int(idlist) | (2 if link_info else 0) | (0x80 if unicode else 0)
             | extra_flags | sum(flag for flag, value in fields if value is not None))
    header = bytearray(76)
    struct.pack_into('<I16sI', header, 0, 76,
                     uuid.UUID('00021401-0000-0000-c000-000000000046').bytes_le, flags)
    struct.pack_into('<iI', header, 56, icon_index, 1)
    data = bytes(header)
    if idlist:
        data += struct.pack('<HH', 2, 0)
    if link_info:
        header_size = 36 if unicode else 28
        volume = struct.pack('<IIII', 17, 3, 0x1234, 16) + b'\0'
        ansi_base = target.encode('cp1252', errors='replace') + b'\0'
        ansi_suffix = suffix.encode('cp1252', errors='replace') + b'\0'
        base_offset = header_size + len(volume)
        suffix_offset = base_offset + len(ansi_base)
        body = volume + ansi_base + ansi_suffix
        offsets = b''
        if unicode:
            base_unicode = target.encode('utf-16-le') + b'\0\0'
            suffix_unicode = suffix.encode('utf-16-le') + b'\0\0'
            offset = header_size + len(body)
            offsets = struct.pack('<II', offset, offset + len(base_unicode))
            body += base_unicode + suffix_unicode
        data += struct.pack('<7I', header_size + len(body), header_size, 1,
                            header_size, base_offset, 0, suffix_offset) + offsets + body
    for _, value in fields:
        if value is not None:
            encoded = value.encode('utf-16-le' if unicode else 'cp1252')
            data += struct.pack('<H', len(encoded) // (2 if unicode else 1)) + encoded
    return data + b'\0' * 4  # ExtraData TerminalBlock


class ShortcutTests(unittest.TestCase):
    def test_installer_fixture_in_fresh_isolated_process(self):
        # The default test collection can populate sys.path incidentally.
        # Run the portable fixture exactly as the separate CI gate does.
        result = subprocess.run(
            [sys.executable, '-I', '-m', 'unittest', 'discover', '-s', 'tests',
             '-p', 'installer_integration.py', '-k', 'test_shortcut_reader_available_without_shell', '-v'],
            cwd=ROOT, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            encoding='utf-8', errors='replace', timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn('test_shortcut_reader_available_without_shell', result.stdout)
        self.assertIn('Ran 1 test', result.stdout)
        self.assertNotIn('skipped', result.stdout)

    def test_unicode_fields_prefer_unicode_linkinfo_including_unaligned_offsets(self):
        target = r'C:\Suite 日本語\bin\mt5sim-gui.exe'
        values = parse_shortcut(shell_link(target, icon_index=-12))
        self.assertEqual(values.target, target)
        self.assertEqual(values.working_directory, WORKDIR)
        self.assertEqual(values.arguments, '')
        self.assertEqual(values.icon_path, ICON)
        self.assertEqual(values.icon_index, -12)

    def test_ansi_linkinfo_suffix_and_absent_optional_fields(self):
        values = parse_shortcut(shell_link(WORKDIR, suffix='mt5sim-gui.exe', unicode=False,
                                         idlist=False, arguments=None, icon=None), ansi_encoding='cp1252')
        self.assertEqual(values.target, TARGET)
        self.assertEqual(values.working_directory, WORKDIR)
        self.assertEqual(values.arguments, '')
        self.assertEqual(values.icon_path, '')

    def test_malformed_header_idlist_offsets_and_stringdata_fail(self):
        data = shell_link()
        bad_clsid = bytearray(data); bad_clsid[4] = 0
        bad_idlist = bytearray(data); struct.pack_into('<H', bad_idlist, 76, 65535)
        bad_size = bytearray(data); struct.pack_into('<I', bad_size, 80, 65535)
        bad_offset = bytearray(data); struct.pack_into('<I', bad_offset, 80 + 28, 4)
        network_only = bytearray(data); struct.pack_into('<I', network_only, 80 + 8, 2)
        for invalid in (b'', data[:75], bad_clsid, bad_idlist, bad_size, bad_offset,
                        network_only, data[:-7]):
            with self.subTest(data=bytes(invalid[:24])):
                with self.assertRaises(ValueError):
                    parse_shortcut(invalid)

    def test_unsupported_target_formats_fail_without_guessing(self):
        for data in (shell_link(link_info=False), shell_link(r'\\server\share\app.exe'),
                     shell_link(r'C:relative.exe'), shell_link(extra_flags=0x100),
                     shell_link(extra_flags=0x1000), shell_link(extra_flags=0x02000000)):
            with self.assertRaises(ValueError):
                parse_shortcut(data)

    def test_verifier_accepts_correct_fields_and_rejects_mismatches(self):
        with tempfile.TemporaryDirectory() as d:
            link = Path(d) / 'Data Manager.lnk'
            link.write_bytes(shell_link())
            # Lexical Windows comparison is portable; the ICO existence check
            # is isolated from the synthetic Windows path on a Linux host.
            with patch('windows_shortcut.Path.is_file', return_value=True):
                verify_shortcut(link, TARGET.upper(), working_directory=WORKDIR, icon=ICON)
                self.assertEqual(link.read_bytes(), shell_link())
                for kwargs, message in (
                    ({'target': r'C:\other.exe'}, 'Wrong shortcut target or arguments'),
                    ({'arguments': '--wait'}, 'Wrong shortcut target or arguments'),
                    ({'working_directory': r'C:\other'}, 'Wrong Simulator shortcut working directory'),
                    ({'working_directory': None}, 'Wrong Simulator shortcut working directory'),
                    ({'icon': r'C:\other.ico'}, 'Wrong Data Manager shortcut icon'),
                    ({'icon': None}, 'Wrong Data Manager shortcut icon'),
                    ({'icon_index': 1}, 'Wrong Data Manager shortcut icon'),
                ):
                    with self.subTest(kwargs=kwargs):
                        link.write_bytes(shell_link(**kwargs))
                        with self.assertRaisesRegex(ValueError, message):
                            verify_shortcut(link, TARGET, working_directory=WORKDIR, icon=ICON)
            link.write_bytes(shell_link())
            with patch('windows_shortcut.Path.is_file', return_value=False):
                with self.assertRaisesRegex(ValueError, 'Wrong Data Manager shortcut icon'):
                    verify_shortcut(link, TARGET, icon=ICON)
            link.write_bytes(b'broken')
            with self.assertRaisesRegex(ValueError, 'Cannot read Windows shortcut.*Data Manager.lnk'):
                verify_shortcut(link, TARGET)
            link.unlink()
            with self.assertRaisesRegex(ValueError, 'Cannot read Windows shortcut.*Data Manager.lnk'):
                verify_shortcut(link, TARGET)


if __name__ == '__main__':
    unittest.main()
