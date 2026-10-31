import importlib.util
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

spec=importlib.util.spec_from_file_location('sdk_preflight',Path(__file__).resolve().parents[1]/'tools/check_cpp_sdk.py')
preflight=importlib.util.module_from_spec(spec);spec.loader.exec_module(preflight)

class SdkPreflightTests(unittest.TestCase):
    def test_collects_failures_and_keeps_later_successes(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=Path(tmp); sdk=r/'include';ea=r/'ea';sdk.mkdir();ea.mkdir()
            (sdk/'first.hpp').write_text('');(sdk/'second.hpp').write_text('')
            (ea/'demo.cpp').write_text('')
            replies=[subprocess.CompletedProcess([],1,'first error',''),subprocess.CompletedProcess([],0,'',''),subprocess.CompletedProcess([],0,'','')]
            with patch.object(preflight.subprocess,'run',side_effect=replies) as execute:
                with self.assertRaisesRegex(RuntimeError,'1/3'):
                    preflight.check(sdk,ea,sdk,[],r/'out','cl',False)
            self.assertEqual(execute.call_count,3)
            rows=json.loads((r/'out/sdk-preflight.json').read_text())
            self.assertEqual([x['ok'] for x in rows],[False,True,True])
            self.assertIn('first error',(r/'out/probe-000.log').read_text())
    def test_windows_negative_case_requires_boundary_diagnostic(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=Path(tmp);sdk=r/'include';ea=r/'ea';sdk.mkdir();ea.mkdir()
            with patch.object(preflight.subprocess,'run',side_effect=[subprocess.CompletedProcess([],0,'',''),subprocess.CompletedProcess([],1,'missing dependency',''),subprocess.CompletedProcess([],1,'global MQL5 SDK','')]):
                with self.assertRaises(RuntimeError):preflight.check(sdk,ea,sdk,[],r/'out','cl',True)
            rows=json.loads((r/'out/sdk-preflight.json').read_text())
            self.assertFalse(rows[1]['ok'])
            self.assertTrue(rows[2]['ok'])
    def test_missing_compiler_is_reported_for_all_cases(self):
        with tempfile.TemporaryDirectory() as tmp:
            r=Path(tmp);sdk=r/'include';ea=r/'ea';sdk.mkdir();ea.mkdir();(sdk/'a.hpp').write_text('')
            with patch.object(preflight.subprocess,'run',side_effect=FileNotFoundError('compiler missing')):
                with self.assertRaises(RuntimeError):preflight.check(sdk,ea,sdk,[],r/'out','cl',False)
            self.assertIn('compiler missing',(r/'out/probe-000.log').read_text())
