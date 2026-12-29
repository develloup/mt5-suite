"""Regression guard for implementation knowledge in active Suite code."""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
# Forbidden historical implementation details, not a source of runtime names.
PRIVATE = re.compile(r'catalog\.sqlite|coverage\.sqlite|marketdata\.json|compressed-index\.sqlite|MT5CPK01|MT5CHK01|\bpartition_slices\b|dukascopy-node@[0-9]+\.[0-9]+\.[0-9]+')


class ComponentBoundaryTests(unittest.TestCase):
    def test_no_private_storage_or_dependency_pins(self):
        violations = []
        for directory in ('tools', 'packaging', 'cpp', '.github/workflows'):
            for path in (ROOT / directory).rglob('*'):
                if path.is_file() and (path.suffix in ('.py', '.cpp', '.hpp', '.h', '.cs', '.nsi', '.nsh', '.cmake', '.yml', '.yaml', '.json', '.sh', '.ps1') or path.name == 'CMakeLists.txt'):
                    for number, line in enumerate(path.read_text(encoding='utf-8').splitlines(), 1):
                        if PRIVATE.search(line):
                            violations.append(f'{path.relative_to(ROOT)}:{number}')
        self.assertEqual(violations, [])

    def test_guard_detects_private_details_without_banning_sqlite(self):
        self.assertIsNotNone(PRIVATE.search('root / "catalog.sqlite"'))
        self.assertIsNotNone(PRIVATE.search('dukascopy-node@7.8.9'))
        self.assertIsNone(PRIVATE.search('sqlite3.connect(application_database)'))
