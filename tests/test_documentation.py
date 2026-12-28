# SPDX-License-Identifier: GPL-3.0-or-later
"""Documentation structure and fail-closed publication guards."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    "check_documentation", ROOT / "tools" / "check_documentation.py"
)
check_documentation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check_documentation)
MARKER = check_documentation.MARKER
validate = check_documentation.validate


class HandbookTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.docs = self.root / "documentation"
        self.docs.mkdir()
        (self.root / "zensical.toml").write_text(
            '[project]\ndocs_dir="documentation"\nsite_dir="documentation-site"\n'
            'nav=[{Home="index.md"}, {Scope="release-scope.md"}]\n', encoding="utf-8"
        )
        self.home = self.docs / "index.md"
        self.home.write_text("# Home\n\n[Scope](release-scope.md)\n", encoding="utf-8")
        self.scope = self.docs / "release-scope.md"
        self.set_scope()
        self.latest = dict(tag_name="v1.1.0", draft=False, prerelease=False,
                           published_at="2026-12-28T12:00:00Z")

    def set_scope(self, version="v1.1.0", status="Reviewed"):
        config_path = self.root / "zensical.toml"
        title = "MarketForge Suite" if version == "UNASSIGNED" else f"MarketForge Suite {version}"
        lines = [line for line in config_path.read_text(encoding="utf-8").splitlines()
                 if not line.startswith("site_name")]
        lines.insert(1, f'site_name="{title}"')
        config_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.scope.write_text(f"# Scope\n\nDocumented release: **{version}**\n\n"
                              f"Review status: **{status}**\n", encoding="utf-8")

    def test_repository_handbook_structure(self):
        validate(ROOT)

    def test_reviewed_latest_stable(self):
        self.assertEqual(validate(self.root, self.latest), "v1.1.0")

    def test_unassigned_scaffold_can_build_but_not_publish(self):
        self.set_scope("UNASSIGNED", "Draft")
        self.home.write_text("# Home\n\n" + MARKER, encoding="utf-8")
        self.assertEqual(validate(self.root), "UNASSIGNED")
        with self.assertRaisesRegex(ValueError, "not reviewed"):
            validate(self.root, self.latest)

    def test_review_marker_blocks_publication(self):
        self.home.write_text("# Home\n" + MARKER, encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Unreviewed pages"):
            validate(self.root, self.latest)

    def test_site_title_must_match_documented_release(self):
        path = self.root / "zensical.toml"
        path.write_text(path.read_text(encoding="utf-8").replace(
            'site_name="MarketForge Suite v1.1.0"', 'site_name="MarketForge Suite v1.2.0"'
        ), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Website title"):
            validate(self.root)

    def test_stale_documentation(self):
        with self.assertRaisesRegex(ValueError, "latest stable release"):
            validate(self.root, {**self.latest, "tag_name": "v1.2.0"})

    def test_unpublished_or_prerelease(self):
        for changed in ({"draft": True}, {"prerelease": True},
                        {"published_at": None}, {"tag_name": "v1.1.0-rc1"}):
            with self.subTest(changed=changed), self.assertRaises(ValueError):
                validate(self.root, {**self.latest, **changed})

    def test_no_rc_documentation_target(self):
        self.set_scope("v1.1.0-rc1", "Draft")
        with self.assertRaisesRegex(ValueError, "exact stable version"):
            validate(self.root)

    def test_marketstore_public_name(self):
        self.home.write_text("# MarketStore\n\nAvailable in v1.1.0.\n", encoding="utf-8")
        validate(self.root)
        for label in ("MarketStore V2", "MarketStore\nV2", "Market Store v3"):
            self.home.write_text(f"# Home\n\n{label}\n", encoding="utf-8")
            with self.subTest(label=label), self.assertRaisesRegex(ValueError, "Use MarketStore"):
                validate(self.root)
        self.home.write_text("# MarketStore\n", encoding="utf-8")
        path = self.root / "zensical.toml"
        path.write_text(path.read_text(encoding="utf-8").replace(
            '{Home="index.md"}', '{"MarketStore V2"="index.md"}'
        ), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Use MarketStore"):
            validate(self.root)

    def test_broken_link_and_escape(self):
        for link in ("missing.md", "../private.md"):
            self.home.write_text(f"# Home\n\n[Link]({link})", encoding="utf-8")
            with self.subTest(link=link), self.assertRaises(ValueError):
                validate(self.root)

    def test_unlisted_markdown_rejected(self):
        (self.docs / "extra.md").write_text("# Extra\n", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "Navigation mismatch"):
            validate(self.root)

    def test_symlinks_rejected(self):
        (self.docs / "linked.md").symlink_to(self.home)
        with self.assertRaisesRegex(ValueError, "Symlinks"):
            validate(self.root)


if __name__ == "__main__":
    unittest.main()
