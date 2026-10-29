"""Run using the fresh build venv's Python (packaging is a build tool)."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest

spec = importlib.util.spec_from_file_location("plan", Path(__file__).parents[1] / "tools/python_build_plan.py")
planner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(planner)


class BuildPlanTests(unittest.TestCase):
    def run_plan(self, declarations):
        with tempfile.TemporaryDirectory() as directory:
            projects = []
            for name, dependencies, backend in declarations:
                path = Path(directory) / (name + ".toml")
                path.write_text('[project]\nname=' + json.dumps(name) + '\ndependencies=' + json.dumps(dependencies) +
                                '\n[build-system]\nrequires=' + json.dumps(backend) + '\n', encoding="utf-8")
                projects.append({"name": name, "metadata": str(path), "extras": []})
            return planner.plan(projects)

    def test_reverse_manifest_and_backend_dependency(self):
        result = self.run_plan([("mt5-consumer", [], ["mt5-common>=0.1"]), ("mt5-common", [], ["hatchling"])])
        self.assertEqual(result["order"], ["mt5-common", "mt5-consumer"])

    def test_missing_models_cannot_be_fixed_by_install_order(self):
        with self.assertRaisesRegex(ValueError, "mt5-trading-models"):
            self.run_plan([("mt5-pipeline", ["mt5-trading-models>=0.1"], [])])

    def test_marker_is_evaluated(self):
        result = self.run_plan([("mt5-common", ['mt5-missing; python_version < "2"'], [])])
        self.assertEqual(result["dependencies"]["mt5-common"], [])

    def test_cycle_is_named(self):
        with self.assertRaisesRegex(ValueError, "Cyclic"):
            self.run_plan([("mt5-a", ["mt5-b"], []), ("mt5-b", ["mt5-a"], [])])

    def test_external_internal_url_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "direct URL"):
            self.run_plan([("mt5-a", ["mt5-b @ https://example.invalid/b.whl"], []), ("mt5-b", [], [])])


if __name__ == "__main__":
    unittest.main()
