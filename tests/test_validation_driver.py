import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
import zipfile

spec = importlib.util.spec_from_file_location("driver", Path(__file__).parents[1] / "tools/validate_python_suite.py")
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)


class ValidationDriverTests(unittest.TestCase):
    def wheel(self, directory, name, requirements=()):
        target = directory / (name + "-0.1-py3-none-any.whl")
        metadata = "Metadata-Version: 2.3\nName: " + name + "\nVersion: 0.1\n"
        metadata += "".join("Requires-Dist: " + r + "\n" for r in requirements)
        with zipfile.ZipFile(target, "w") as archive:
            archive.writestr(name + "-0.1.dist-info/METADATA", metadata)
        return target

    def test_internal_dependency_cannot_fall_back_to_public_index(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            common = self.wheel(root, "mt5_trading_common")
            pipeline = self.wheel(root, "mt5_trading_pipeline", ["mt5-trading-common>=0.1", "mt5-trading-models>=0.1"])
            with self.assertRaisesRegex(ValueError, "mt5-trading-models"):
                driver.check_internal_dependencies([common, pipeline])
            pipeline = self.wheel(root, "mt5_trading_pipeline", ["mt5-trading-common>=0.1"])
            self.assertEqual(len(driver.check_internal_dependencies([common, pipeline])), 2)

    def test_existing_environment_is_never_deleted_or_reused(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            marker = root / "important.txt"
            marker.write_text("keep")
            with self.assertRaises(ValueError):
                driver.create_venv(root)
            self.assertEqual(marker.read_text(), "keep")

    def test_manifest_is_relative_to_its_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "common").mkdir()
            (root / "common/pyproject.toml").write_text('[project]\nname="mt5-trading-common"\n')
            manifest = root / "suite.json"
            manifest.write_text(json.dumps({"projects": [{"path": "common"}]}))
            self.assertEqual(driver.load_projects(manifest)[0]["source"], (root / "common").resolve())

    def test_failure_is_recorded(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with self.assertRaises(FileNotFoundError):
                driver.validate(root / "missing.json", root / "run", "base")
            summary = json.loads((root / "run/summary.json").read_text())
            self.assertFalse(summary["success"])
            self.assertIn("error", summary)

    def test_fresh_venv_is_isolated_and_has_no_build_tools(self):
        with tempfile.TemporaryDirectory() as tmp:
            python = driver.create_venv(Path(tmp) / ".venv")
            subprocess.run([str(python), "-I", "-c",
                "import site,sys,importlib.util; "
                "assert sys.prefix!=sys.base_prefix; assert not site.ENABLE_USER_SITE; "
                "assert importlib.util.find_spec('build') is None"], check=True)


if __name__ == "__main__":
    unittest.main()
