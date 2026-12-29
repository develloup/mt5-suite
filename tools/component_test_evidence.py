"""Suite-owned evidence of component-owned test runs (not individual assertions)."""
import hashlib
from pathlib import Path
import xml.etree.ElementTree as ET

POLICY = 'common-simulator-v1'
POLICY_KEY = 'component_test_policy'
# Cross-language Python benchmark tests belong to the simulator, but run with
# the Python build environment, not with a second Python stack in the C++ job.
NATIVE_REPORTS = {'common_cpp': 'common-tests.xml', 'simulator_cpp': 'simulator-tests.xml'}
PYTHON_REPORTS = {'common_py': 'common-python-tests.xml', 'simulator_cpp': 'simulator-python-tests.xml'}


def enabled(lock):
    return lock.get('build', {}).get(POLICY_KEY) == POLICY


def identity(entry):
    return {key: entry[key] for key in ('repository', 'commit')}


def report_digest(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def junit_counts(path):
    path = Path(path)
    if not path.is_file() or path.is_symlink():
        raise ValueError(f'Missing component test report: {path}')
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        raise ValueError(f'Invalid component test report: {path}') from exc
    if root.tag not in ('testsuite', 'testsuites'):
        raise ValueError(f'Invalid component test report: {path}')
    cases = list(root.iter('testcase'))
    failed = sum((any(case.find(tag) is not None for tag in ('failure', 'error'))
                  or case.get('status') in ('fail', 'failed', 'error'))
                 for case in cases)
    skipped = sum(case.find('skipped') is not None or case.get('status') in ('notrun', 'disabled', 'skipped')
                  for case in cases)
    # Check the declared totals as well as the actual cases. Do not treat an
    # empty or all-skipped test process as a successful qualification.
    if (failed or not cases or skipped == len(cases)
            or any(int(suite.get(key, '0')) for suite in root.iter()
                   if suite.tag in ('testsuite', 'testsuites') for key in ('failures', 'errors'))):
        raise ValueError(f'Component tests failed or no test ran: {path}')
    return {'tests': len(cases), 'skipped': skipped, 'passed': len(cases) - skipped}


def receipt(entry, path):
    path = Path(path)
    counts = junit_counts(path)
    return {'source': identity(entry), 'report': path.name,
            'sha256': report_digest(path), **counts}


def conventions_identity(lock):
    workspace = lock.get('workspace_layout')
    if not isinstance(workspace, dict) or not workspace.get('layout_sha256'):
        raise ValueError('Missing frozen Common workspace contract for component qualification')
    return {'common_py': identity(lock['components']['common_py']),
            'common_cpp': identity(lock['components']['common_cpp']),
            'workspace_sha256': workspace['layout_sha256']}


def expected_reports(lock, cell):
    if not enabled(lock):
        return {}
    if cell.startswith('marketforge-cpp-'):
        return NATIVE_REPORTS
    if cell.startswith('marketforge-python-') and cell.endswith('-base'):
        return PYTHON_REPORTS
    return {}


def verify_cell(lock, cell, summary, directory):
    """Re-read reports at assembly; a success flag alone cannot qualify a cell."""
    expected = expected_reports(lock, cell)
    if not expected:
        return None
    if cell.startswith('marketforge-cpp-') and summary.get('conventions') != conventions_identity(lock):
        raise ValueError('Missing or inconsistent Common binding qualification: ' + cell)
    actual = summary.get('component_tests')
    if not isinstance(actual, dict) or set(actual) != set(expected):
        raise ValueError('Missing component test evidence: ' + cell)
    verified = {key: receipt(lock['components'][key], Path(directory) / filename)
                for key, filename in expected.items()}
    if verified != actual:
        raise ValueError('Inconsistent component test evidence: ' + cell)
    return verified


def verify_compact(lock, records, cells):
    """Recheck source identities and required cells in compact publication evidence."""
    expected = {cell: expected_reports(lock, cell) for cell in cells}
    expected = {cell: reports for cell, reports in expected.items() if reports}
    if not isinstance(records, dict) or set(records) != set(expected):
        raise ValueError('Incomplete component test publication evidence')
    for cell, reports in expected.items():
        if not isinstance(records[cell], dict) or set(records[cell]) != set(reports):
            raise ValueError('Incomplete component test publication evidence: ' + cell)
        for key, filename in reports.items():
            row = records[cell][key]
            if (not isinstance(row, dict) or set(row) != {'source', 'report', 'sha256', 'tests', 'skipped', 'passed'}
                    or row['source'] != identity(lock['components'][key]) or row['report'] != filename
                    or not isinstance(row['sha256'], str) or len(row['sha256']) != 64
                    or any(ch not in '0123456789abcdef' for ch in row['sha256'])
                    or any(type(row[k]) is not int or row[k] < 0 for k in ('tests', 'skipped', 'passed'))
                    or row['passed'] == 0 or row['tests'] != row['passed'] + row['skipped']):
                raise ValueError('Invalid component test publication evidence: ' + cell)
