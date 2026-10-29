import ast
import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).parents[1] / "tools/validate_python_suite.py"
spec = importlib.util.spec_from_file_location("driver_utf8", SCRIPT)
driver = importlib.util.module_from_spec(spec)
spec.loader.exec_module(driver)


class Utf8SubprocessTests(unittest.TestCase):
    def test_capture_uses_utf8_even_with_legacy_parent_encoding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "Grüße → 測試"
            root.mkdir()
            log = root / "commands.log"
            code = ('import json,sys; '
                    'assert sys.flags.isolated and sys.flags.utf8_mode; '
                    'print(json.dumps({"value":"Grüße → 測試"},ensure_ascii=False))')
            # -I ignores this deliberately conflicting environment setting.
            # Simulate cp1252 decoding in the parent independently of its OS.
            with patch.dict("os.environ", {"PYTHONUTF8": "0"}), patch("locale.getencoding", return_value="cp1252"):
                result = driver.execute([sys.executable, "-X", "utf8", "-I", "-c", code],
                                        cwd=root, log=log, capture=True)
            self.assertEqual(json.loads(result)["value"], "Grüße → 測試")

    def test_redirected_unicode_stdout_and_stderr_are_preserved(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            log = root / "commands.log"
            driver.execute([sys.executable, "-X", "utf8", "-I", "-c",
                            'import sys; print("stdout → 測試"); print("stderr → Grüße",file=sys.stderr)'],
                           cwd=root, log=log)
            content = log.read_text(encoding="utf-8")
            self.assertIn("stdout → 測試", content.splitlines())
            self.assertIn("stderr → Grüße", content.splitlines())

    def test_every_direct_python_execution_sets_utf8_in_isolated_mode(self):
        commands = []
        for node in ast.walk(ast.parse(SCRIPT.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "execute":
                argument = node.args[0]
                if isinstance(argument, ast.List) and isinstance(argument.elts[0], ast.Name):
                    flags = [item.value for item in argument.elts[1:4] if isinstance(item, ast.Constant)]
                    self.assertEqual(flags, ["-X", "utf8", "-I"])
                    commands.append(argument.elts[0].id)
        self.assertIn("runtime", commands)
        self.assertIn("resolver", commands)
        self.assertIn("python", commands)


if __name__ == "__main__":
    unittest.main()
