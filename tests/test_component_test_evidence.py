import copy
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location('component_test_evidence', ROOT/'tools/component_test_evidence.py')
ev = importlib.util.module_from_spec(spec)
spec.loader.exec_module(ev)


class ComponentTestEvidenceTests(unittest.TestCase):
    def setUp(self):
        self.lock = {'build': {ev.POLICY_KEY: ev.POLICY},
                     'workspace_layout': {'layout_sha256': 'd'*64},
                     'components': {key: {'repository': 'test/'+key, 'commit': ch*40}
                                    for key, ch in [('common_py', 'a'), ('common_cpp', 'b'), ('simulator_cpp', 'c')]}}

    def test_native_and_python_cells_and_publication(self):
        cells = ['marketforge-cpp-linux', 'marketforge-python-linux-3.12-base', 'marketforge-python-linux-3.12-full']
        records = {}
        with tempfile.TemporaryDirectory() as tmp:
            directory = Path(tmp)
            for cell in cells[:2]:
                reports = ev.expected_reports(self.lock, cell)
                for name in reports.values():
                    (directory/name).write_text('<testsuite failures="0"><testcase name="a"/><testcase name="b"><skipped/></testcase></testsuite>')
                summary = {'component_tests': {key: ev.receipt(self.lock['components'][key], directory/name) for key, name in reports.items()},
                           'conventions': ev.conventions_identity(self.lock)}
                records[cell] = ev.verify_cell(self.lock, cell, summary, directory)
                if cell == cells[0]:
                    with self.assertRaises(ValueError):
                        ev.verify_cell(self.lock, cell, {**summary, 'conventions': {}}, directory)
                (directory/next(iter(reports.values()))).write_text('<testsuite><testcase name="changed"/></testsuite>')
                with self.assertRaises(ValueError):
                    ev.verify_cell(self.lock, cell, summary, directory)
            self.assertIsNone(ev.verify_cell(self.lock, cells[2], {}, directory))
            ev.verify_compact(self.lock, records, cells)
            bad = copy.deepcopy(records)
            bad[cells[0]]['common_cpp']['source']['commit'] = 'f'*40
            with self.assertRaises(ValueError):
                ev.verify_compact(self.lock, bad, cells)
            with self.assertRaises(ValueError):
                ev.verify_compact(self.lock, {}, cells)
            self.assertIsNone(ev.verify_cell({'build': {}}, cells[0], {}, directory))

    def test_new_policy_requires_frozen_workspace_contract(self):
        lock = copy.deepcopy(self.lock)
        del lock['workspace_layout']
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaisesRegex(ValueError, 'Missing frozen Common workspace contract'):
                ev.verify_cell(lock, 'marketforge-cpp-linux', {}, Path(tmp))

    def test_failed_empty_skipped_and_missing_reports(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/'report.xml'
            with self.assertRaises(ValueError):
                ev.junit_counts(path)
            for xml in ('<testsuite/>', '<testsuite><testcase><skipped/></testcase></testsuite>',
                        '<testsuite><testcase><failure/></testcase></testsuite>',
                        '<testsuite errors="1"><testcase/></testsuite>', '<broken>'):
                with self.subTest(xml=xml), self.assertRaises(ValueError):
                    path.write_text(xml)
                    ev.junit_counts(path)
