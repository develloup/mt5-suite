import importlib.util
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qs, urlsplit

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("native_cache_policy", ROOT / ".github/actions/restore-native-cache/policy.py")
policy = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(policy)


class NativeCachePolicyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        root = Path(self.tmp.name)
        event = root / "event.json"
        event.write_text(json.dumps({"repository": {"default_branch": "main"}}), encoding="utf-8")
        self.env = {"GITHUB_EVENT_PATH": str(event), "GITHUB_REF": "refs/heads/topic",
                    "GITHUB_BASE_REF": "release", "GITHUB_REPOSITORY": "owner/suite",
                    "CACHE_TOKEN": "test-token", "CACHE_PRIMARY_KEY": "native-os-hash-run",
                    "CACHE_RESTORE_KEYS": "native-os-hash-\nlegacy-os-",
                    "CACHE_DIRECTORY": str(root / "binaries")}

    def test_prefix_restore_is_success_without_inventory_request(self):
        with patch.object(policy, "existing_cache") as inventory:
            state, _ = policy.guard({**self.env, "CACHE_MATCHED_KEY": "native-os-hash-old-run"})
        self.assertEqual(state, "restored")
        inventory.assert_not_called()

    def test_true_miss_allows_cold_build_and_removes_partial_files(self):
        directory = Path(self.env["CACHE_DIRECTORY"])
        directory.mkdir()
        (directory / "partial.zip").write_bytes(b"incomplete")
        with patch.object(policy, "read_page", return_value=[]) as request:
            state, _ = policy.guard(self.env)
        self.assertEqual(state, "cold")
        self.assertFalse(directory.exists())
        refs = {parse_qs(urlsplit(call.args[0]).query)["ref"][0] for call in request.call_args_list}
        self.assertEqual(refs, {"refs/heads/topic", "refs/heads/main", "refs/heads/release"})

    def test_existing_prefix_cache_blocks_automatic_rebuild(self):
        def inventory(url, token):
            query = parse_qs(urlsplit(url).query)
            if query["ref"] == ["refs/heads/main"] and query["key"] == ["native-os-hash-"]:
                return [{"key": "native-os-hash-old-run", "ref": "refs/heads/main"}]
            return []
        with patch.object(policy, "read_page", side_effect=inventory):
            with self.assertRaisesRegex(RuntimeError, "could not be restored after 3 attempts"):
                policy.guard(self.env)

    def test_other_branch_cache_is_not_accessible(self):
        with patch.object(policy, "read_page", return_value=[{"key": "native-os-hash-run", "ref": "refs/heads/other"}]):
            self.assertIsNone(policy.existing_cache(self.env))

    def test_pr_merge_ref_and_base_are_included(self):
        refs = policy.accessible_refs({**self.env, "GITHUB_REF": "refs/pull/42/merge"})
        self.assertEqual(refs, ["refs/pull/42/merge", "refs/heads/main", "refs/heads/release"])

    def test_inventory_failure_cannot_be_a_cold_build(self):
        with patch.object(policy, "read_page", side_effect=RuntimeError("service unavailable")):
            with self.assertRaisesRegex(RuntimeError, "service unavailable"):
                policy.guard(self.env)

    def test_missing_token_fails_without_network(self):
        with patch.object(policy, "urlopen") as request:
            with self.assertRaisesRegex(RuntimeError, "actions: read"):
                policy.guard({**self.env, "CACHE_TOKEN": ""})
        request.assert_not_called()

    def test_transient_http_error_retries_then_succeeds(self):
        failed = HTTPError("https://api.github.com/test", 503, "busy", {}, None)
        response = io.BytesIO(b'{"actions_caches": []}')
        with patch.object(policy, "urlopen", side_effect=[failed, response]) as request, patch.object(policy.time, "sleep") as sleep:
            self.assertEqual(policy.read_page("https://api.github.com/test", "token"), [])
        self.assertEqual(request.call_count, 2)
        sleep.assert_called_once_with(2)

    def test_persistent_network_failure_has_bounded_retries(self):
        with patch.object(policy, "urlopen", side_effect=URLError("offline")) as request, patch.object(policy.time, "sleep") as sleep:
            with self.assertRaisesRegex(RuntimeError, "after 3 attempts"):
                policy.read_page("https://api.github.com/test", "token")
        self.assertEqual(request.call_count, 3)
        self.assertEqual(sleep.call_count, 2)

    def test_permission_failure_is_not_retried_or_treated_as_absence(self):
        failed = HTTPError("https://api.github.com/test", 403, "forbidden", {}, None)
        with patch.object(policy, "urlopen", side_effect=failed) as request:
            with self.assertRaisesRegex(RuntimeError, "HTTP 403"):
                policy.read_page("https://api.github.com/test", "token")
        self.assertEqual(request.call_count, 1)

    def test_malformed_inventory_is_not_absence(self):
        with patch.object(policy, "urlopen", return_value=io.BytesIO(b'{}')):
            with self.assertRaisesRegex(RuntimeError, "Invalid cache inventory"):
                policy.read_page("https://api.github.com/test", "token")

    def test_failed_guard_does_not_enable_build_or_save(self):
        output = Path(self.tmp.name) / "output.txt"
        env = {**self.env, "GITHUB_OUTPUT": str(output)}
        with patch.dict(policy.os.environ, env, clear=True), patch.object(policy, "existing_cache", return_value="native-os-hash-old"), patch("builtins.print"):
            self.assertEqual(policy.main(), 1)
        self.assertFalse(output.exists())

    def test_successful_guard_sets_ready_output(self):
        output = Path(self.tmp.name) / "output.txt"
        env = {**self.env, "GITHUB_OUTPUT": str(output), "CACHE_MATCHED_KEY": "native-os-hash-old"}
        with patch.dict(policy.os.environ, env, clear=True), patch("builtins.print"):
            self.assertEqual(policy.main(), 0)
        self.assertEqual(output.read_text(encoding="utf-8"), "ready=true\nstate=restored\n")

    def test_workflow_uses_guard_and_save_is_gated(self):
        workflow = (ROOT / ".github/workflows/build-cpp.yml").read_text(encoding="utf-8")
        self.assertIn("uses: ./.github/actions/restore-native-cache", workflow)
        # Reusable workflows inherit the caller's permissions. The release
        # caller also needs contents: write, unlike the standalone build.
        standalone = (ROOT / ".github/workflows/build-cpp-standalone.yml").read_text(encoding="utf-8")
        suite = (ROOT / ".github/workflows/build-suite.yml").read_text(encoding="utf-8")
        self.assertIn("permissions:\n  contents: read\n  actions: read", standalone)
        self.assertIn("uses: ./.github/workflows/build-cpp.yml", standalone)
        self.assertNotIn("workflow_dispatch:", workflow)
        self.assertIn("permissions:\n  contents: read\n  actions: read", suite)
        legacy = suite.split("\n  cpp:\n", 1)[1].split("\n  cpp-release:\n", 1)[0]
        release = suite.split("\n  cpp-release:\n", 1)[1].split("\n  dsl:\n", 1)[0]
        self.assertIn("uses: ./.github/workflows/build-cpp.yml", legacy)
        self.assertNotIn("permissions:", legacy)
        self.assertIn("permissions:\n      contents: write\n      actions: read", release)
        self.assertIn("uses: ./.github/workflows/build-cpp.yml", release)
        self.assertIn("steps.native-cache.outputs.ready == 'true'", workflow)
        action = (ROOT / ".github/actions/restore-native-cache/action.yml").read_text(encoding="utf-8")
        self.assertEqual(action.count("uses: actions/cache/restore@v6"), 3)
        self.assertIn("steps.second.outputs.cache-matched-key == ''", action)


if __name__ == "__main__":
    unittest.main()
