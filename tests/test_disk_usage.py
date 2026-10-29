import ast
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
import zipfile

SCRIPT = Path(__file__).parents[1] / "tools/validate_python_suite.py"
spec = importlib.util.spec_from_file_location("driver_disk", SCRIPT)
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)


class DiskUsageTests(unittest.TestCase):
    def test_cleanup_only_removes_run_owned_directories(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            run = root / "run"
            run.mkdir()
            own = run / ".venv-build"
            own.mkdir()
            outside = root / "other-project"
            outside.mkdir()
            driver.discard(run, own)
            self.assertFalse(own.exists())
            with self.assertRaises(ValueError):
                driver.discard(run, outside)
            with self.assertRaises(ValueError):
                driver.discard(run, run)
            self.assertTrue(outside.exists())

    def test_command_temp_is_private_and_removed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            result = driver.execute([sys.executable, "-X", "utf8", "-I", "-c",
                'import os,tempfile; from pathlib import Path; '
                'p=Path(tempfile.gettempdir()); (p/"pip-unpack-fixture").write_bytes(b"data"); '
                'assert os.environ["TMPDIR"]==os.environ["TEMP"]==os.environ["TMP"]; print(p)'],
                cwd=root, log=root / "commands.log", capture=True)
            temporary = Path(result.strip())
            self.assertEqual(temporary.parent, root)
            self.assertFalse(temporary.exists())

    def test_torch_policy_uses_declared_constraints(self):
        plan = {"install": {"common": ["torch>=2.0", "numpy"], "pipeline": ["Torch<3"]}}
        self.assertEqual(driver.torch_requirements(plan), ["Torch<3", "torch>=2.0"])
        self.assertEqual(driver.torch_requirements({"install": {"common": ["numpy"]}}), [])
        with self.assertRaises(ValueError):
            driver.torch_requirements({"install": {"common": ["torch @ https://example.invalid/gpu.whl"]}})

    def test_cpu_metadata_is_pinned_and_gpu_requirements_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            wheel = Path(tmp) / "torch.whl"
            def write(extra):
                with zipfile.ZipFile(wheel, "w") as archive:
                    archive.writestr("torch-1.dist-info/METADATA",
                        "Metadata-Version: 2.3\nName: torch\nVersion: 2.5.0+cpu\n" + extra)
            write("Requires-Dist: filelock\n")
            self.assertEqual(driver.cpu_torch_contract(wheel), "2.5.0+cpu")
            write("Requires-Dist: nvidia-cublas-cu12\n")
            with self.assertRaisesRegex(ValueError, "GPU"):
                driver.cpu_torch_contract(wheel)

    def test_all_pip_commands_disable_cache_explicitly(self):
        found = 0
        for node in ast.walk(ast.parse(SCRIPT.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "execute":
                argument = node.args[0]
                if isinstance(argument, ast.List):
                    literals = [item.value for item in argument.elts if isinstance(item, ast.Constant)]
                    if "pip" in literals:
                        self.assertIn("--no-cache-dir", literals)
                        found += 1
        self.assertGreater(found, 5)

    def test_disk_report_records_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            driver.disk_report(root, "start")
            record = json.loads((root / "disk-usage.json").read_text())[0]
            self.assertEqual(record["stage"], "start")
            self.assertGreater(record["total"], 0)


if __name__ == "__main__":
    unittest.main()
