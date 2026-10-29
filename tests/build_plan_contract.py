"""Run using the fresh build venv's Python (packaging is a build tool)."""
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import zipfile
import subprocess
import sys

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


class CpuTorchContractTests(unittest.TestCase):
    def check(self, requirements, system="Windows", **environment):
        with tempfile.TemporaryDirectory() as tmp:
            wheel = Path(tmp) / "torch.whl"
            with zipfile.ZipFile(wheel, "w") as archive:
                archive.writestr("torch-1.dist-info/METADATA",
                    "Metadata-Version: 2.3\nName: torch\nVersion: 2.5.0+cpu\n" +
                    "".join("Requires-Dist: " + text + "\n" for text in requirements))
            return planner.cpu_torch_contract(wheel, {"platform_system": system, **environment})

    def test_reported_linux_cuda_requirement_is_inactive_on_windows(self):
        requirement = 'cuda-toolkit[cublas,cudart,cufft,cufile,cupti,cusolver,cusparse,nvjitlink,nvrtc,nvtx]==13.2.2; platform_system == "Linux"'
        self.assertEqual(self.check([requirement]), "2.5.0+cpu")
        with self.assertRaisesRegex(ValueError, "active GPU"):
            self.check([requirement], "Linux")

    def test_unconditional_gpu_dependency_is_rejected_on_both_platforms(self):
        for system in ["Windows", "Linux"]:
            with self.subTest(system=system), self.assertRaisesRegex(ValueError, "active GPU"):
                self.check(["nvidia_cublas_cu12"], system)

    def test_windows_only_dependency_is_rejected_on_windows(self):
        requirement = 'cuda-toolkit; platform_system == "Windows"'
        with self.assertRaisesRegex(ValueError, "active GPU"):
            self.check([requirement])
        self.assertEqual(self.check([requirement], "Linux"), "2.5.0+cpu")

    def test_combined_markers_and_unselected_extras(self):
        requirements = ['cuda-toolkit; platform_system == "Linux" and python_version >= "3.14"',
                        'nvidia-cublas-cu12; extra == "cuda"', 'filelock']
        self.assertEqual(self.check(requirements, "Linux", python_version="3.13"), "2.5.0+cpu")
        with self.assertRaisesRegex(ValueError, "active GPU"):
            self.check(requirements, "Linux", python_version="3.14")

    def test_command_line_validates_in_target_interpreter(self):
        with tempfile.TemporaryDirectory() as tmp:
            wheel = Path(tmp) / "torch.whl"
            with zipfile.ZipFile(wheel, "w") as archive:
                archive.writestr("torch-1.dist-info/METADATA",
                    "Metadata-Version: 2.3\nName: torch\nVersion: 2.5.0+cpu\nRequires-Dist: filelock\n")
            result = subprocess.run([sys.executable, "-X", "utf8", "-I", planner.__file__,
                                     "--cpu-torch", str(wheel)], capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(result.stdout), "2.5.0+cpu")


if __name__ == "__main__":
    unittest.main()
