"""Unit tests do not require real market data or installed MT5 packages."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import tempfile
import unittest

MODULE = Path(__file__).resolve().parents[1] / "tools" / "validate_dsl_release.py"
spec = importlib.util.spec_from_file_location("validate_dsl_release_p29", MODULE)
assert spec and spec.loader
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def _fixture(tmp_path: Path) -> tuple[Path, Path]:
    repo, dest = tmp_path / "repo", tmp_path / "stage"
    (repo / "models").mkdir(parents=True)
    (dest / "models").mkdir(parents=True)
    (repo / "models" / "source.pisl").write_text("module test\n")
    (repo / "models" / "a.yaml").write_text("id: test\n")
    (dest / "models" / "a.yaml").write_text("id: test\n")
    entry = {"source": "models/source.pisl", "target": "models/a.yaml", "export": "test",
             "source_sha256": mod.sha256(repo / "models/source.pisl"),
             "generated_sha256": mod.sha256(dest / "models/a.yaml"),
             "reference_sha256": mod.sha256(repo / "models/a.yaml")}
    (dest / "dsl-export-manifest.json").write_text(json.dumps({
        "schema_version": "1.0", "language": "pisl", "files": [entry]}))
    return repo, dest


class DslReleaseValidation(unittest.TestCase):
    def test_valid_manifest(self):
        with tempfile.TemporaryDirectory() as directory:
            repo, dest = _fixture(Path(directory))
            self.assertEqual(len(mod.check_manifest(repo, dest, language="pisl", count=1)["files"]), 1)

    def test_rejects_invalid_manifests(self):
        for mutation in ("source", "generated", "reference", "traversal", "extra", "duplicate"):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as directory:
                repo, dest = _fixture(Path(directory))
                manifest_path = dest / "dsl-export-manifest.json"
                obj = json.loads(manifest_path.read_text())
                if mutation == "source":
                    (repo / "models/source.pisl").write_text("changed")
                elif mutation == "generated":
                    (dest / "models/a.yaml").write_text("changed")
                elif mutation == "reference":
                    (repo / "models/a.yaml").write_text("changed")
                elif mutation == "traversal":
                    obj["files"][0]["target"] = "../outside.yaml"
                elif mutation == "extra":
                    (dest / "models/extra.yaml").write_text("id: extra")
                else:
                    obj["files"].append(obj["files"][0].copy())
                manifest_path.write_text(json.dumps(obj))
                with self.assertRaises(mod.ReleaseGateError):
                    mod.check_manifest(repo, dest, language="pisl", count=(2 if mutation == "duplicate" else 1))

    def test_release_gate_requires_sources(self):
        with tempfile.TemporaryDirectory() as directory:
            tmp_path = Path(directory)
            with self.assertRaisesRegex(mod.ReleaseGateError, "P28 repository tool missing"):
                mod.release_gate(tmp_path / "models", tmp_path / "orchestrations", tmp_path / "dist")


if __name__ == "__main__":
    unittest.main()
