"""P30 deterministic DSL archive and strict rejection contracts (stdlib only)."""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
import zipfile

FILE = Path(__file__).resolve().parents[1] / "tools" / "package_dsl_release.py"
spec = importlib.util.spec_from_file_location("package_dsl_release_p30", FILE)
assert spec and spec.loader
pkg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pkg)


def stage_fixture(tmp_path: Path) -> Path:
    stage = tmp_path / "stage"
    summary = {"schema_version": "1.0", "stage": "mt5-suite-dsl-p29", "artifacts": []}
    for repo, language, count in (("mt5-models", "pisl", 8), ("mt5-orchestrations", "orsl", 24)):
        root = stage / repo
        root.mkdir(parents=True)
        rows = []
        for i in range(count):
            target = f"models/config_{i}.yaml" if language == "pisl" else f"orchestrations/config_{i}.yaml"
            file = root / target
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(f"id: config_{i}\n")
            rows.append({"source": "definitions/base." + language, "target": target,
                         "generated_sha256": pkg.digest(file.read_bytes())})
        manifest = root / "dsl-export-manifest.json"
        manifest.write_text(json.dumps({"schema_version": "1.0", "language": language, "files": rows}))
        summary["artifacts"].append({"repository": repo, "manifest_sha256": pkg.digest(manifest.read_bytes()),
                                     "configuration_count": count})
    (stage / "dsl-release-manifest.json").write_text(json.dumps(summary))
    return stage


class PackageDslReleaseP30(unittest.TestCase):
    def test_reproducible_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = stage_fixture(root)
            a, b = root / "a.zip", root / "b.zip"
            self.assertEqual(pkg.package_release(stage, a), pkg.package_release(stage, b))
            self.assertEqual(a.read_bytes(), b.read_bytes())
            with zipfile.ZipFile(a) as z:
                self.assertEqual(len(z.namelist()), 35)
                self.assertEqual(z.namelist(), sorted(z.namelist()))
                self.assertTrue(all(z.getinfo(name).date_time == (1980, 1, 1, 0, 0, 0) for name in z.namelist()))

    def test_existing_archive_not_overwritten(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = stage_fixture(root)
            archive = root / "release.zip"
            archive.write_bytes(b"existing")
            with self.assertRaisesRegex(pkg.PackagingError, "overwrite"):
                pkg.package_release(stage, archive)
            self.assertEqual(archive.read_bytes(), b"existing")

    def test_corruption_fails_closed(self):
        for kind in ("tamper_yaml", "tamper_manifest", "extra", "duplicate", "traversal", "symlink", "wrong_count", "wrong_language"):
            with self.subTest(kind=kind), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                stage = stage_fixture(root)
                repo = stage / "mt5-models"
                manifest_file = repo / "dsl-export-manifest.json"
                release_file = stage / "dsl-release-manifest.json"
                manifest = json.loads(manifest_file.read_text())
                if kind == "tamper_yaml":
                    (repo / "models/config_0.yaml").write_text("tampered")
                elif kind == "tamper_manifest":
                    manifest_file.write_text("{}")
                elif kind == "extra":
                    (repo / "models/extra.yaml").write_text("unexpected")
                elif kind == "duplicate":
                    manifest["files"][1]["target"] = manifest["files"][0]["target"]
                elif kind == "traversal":
                    manifest["files"][0]["target"] = "../escaped.yaml"
                elif kind == "symlink":
                    (repo / "models/link.yaml").symlink_to("config_0.yaml")
                elif kind == "wrong_count":
                    release = json.loads(release_file.read_text())
                    release["artifacts"][0]["configuration_count"] = 7
                    release_file.write_text(json.dumps(release))
                else:
                    manifest["language"] = "orsl"
                if kind in ("duplicate", "traversal", "wrong_language"):
                    manifest_file.write_text(json.dumps(manifest))
                    release = json.loads(release_file.read_text())
                    release["artifacts"][0]["manifest_sha256"] = pkg.digest(manifest_file.read_bytes())
                    release_file.write_text(json.dumps(release))
                with self.assertRaises(pkg.PackagingError):
                    pkg.package_release(stage, root / "out.zip")
                self.assertFalse((root / "out.zip").exists())

    def test_archive_inside_stage_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            stage = stage_fixture(root)
            for archive in (stage / "archive.zip", root / "stage" / ".." / "stage" / "archive.zip"):
                with self.subTest(archive=archive):
                    with self.assertRaisesRegex(pkg.PackagingError, "outside"):
                        pkg.package_release(stage, archive)
                    self.assertFalse(archive.exists())

    def test_cli_missing_input(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            self.assertEqual(pkg.main(["--stage-dir", str(root / "missing"), "--archive", str(root / "out.zip")]), 1)


if __name__ == "__main__":
    unittest.main()
