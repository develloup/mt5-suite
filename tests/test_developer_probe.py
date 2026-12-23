import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('developer_probe',ROOT/'packaging/python/developer_probe.py')
probe=importlib.util.module_from_spec(spec)
spec.loader.exec_module(probe)


class DeveloperProbeTests(unittest.TestCase):
    def test_missing_compiler_is_not_qualified(self):
        with patch.dict(os.environ,{'MF_MSVC_READY':''}), patch.object(probe.subprocess,'run') as run:
            self.assertFalse(probe.probe()['compiler_probe'])
            run.assert_not_called()

    def test_compile_and_execute_are_required(self):
        with patch.dict(os.environ,{'MF_MSVC_READY':'1'}), patch.object(probe.shutil,'which',return_value='cl.exe'), patch.object(probe.subprocess,'run') as run:
            self.assertTrue(probe.probe()['compiler_probe'])
            self.assertEqual(run.call_count,2)
            self.assertIn('/MD',run.call_args_list[0].args[0])
            self.assertTrue(all(call.kwargs['check'] for call in run.call_args_list))
            run.side_effect=RuntimeError('compiler failed')
            with self.assertRaisesRegex(RuntimeError,'compiler failed'):probe.probe()
