import importlib.util
import json
from pathlib import Path
import sqlite3
import struct
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).parents[1]

def load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "tools" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

driver = load("build_cpp_suite")
fixture = load("cpp_integration_fixture")


class CppWorkflowTests(unittest.TestCase):
    def test_dependency_baseline_matches_checkout(self):
        config = driver.config()
        dependencies = json.loads((ROOT / "cpp/vcpkg.json").read_text())
        self.assertEqual(config["dependencies"]["vcpkg"], dependencies["builtin-baseline"])

    def test_resolve_needs_no_custom_repository_variables(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "outputs"
            with patch.dict("os.environ", {"SUITE_OWNER": "develloup", "GITHUB_OUTPUT": str(output)}):
                driver.resolve()
            rows = dict(line.split("=", 1) for line in output.read_text().splitlines())
            self.assertEqual(rows["common_repository"], "develloup/mt5-trading-common-cpp")
            self.assertEqual(len(rows["lightgbm_ref"]), 40)

    def test_fixture_contains_ticks_and_required_m1_partitions(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = fixture.generate(Path(tmp))
            with sqlite3.connect(store / "catalog.sqlite") as db:
                rows = db.execute("SELECT dataset,day,path FROM blocks").fetchall()
            datasets = {tuple(json.loads(row[0])) for row in rows}
            self.assertEqual(datasets, {("dukascopy", "EURUSD", "ticks", "base"),
                                        ("dukascopy", "EURUSD", "candles", "M1")})
            for dataset, day, filename in rows:
                data = (store / filename).read_bytes()
                magic, version, schema, count, width, first, last, digest = struct.unpack("<8sIIQQqq32s", data[:80])
                self.assertEqual(magic, b"MT5MDS01")
                self.assertEqual(len(data), 80 + count * width)
                self.assertEqual(first // 86_400_000, day)
                self.assertEqual(last // 86_400_000, day)
                import hashlib
                self.assertEqual(hashlib.sha256(data[80:]).digest(), digest)


if __name__ == "__main__":
    unittest.main()
