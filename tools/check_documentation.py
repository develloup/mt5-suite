# SPDX-License-Identifier: GPL-3.0-or-later
"""Validate the public handbook and fail closed at the release publication gate."""

import argparse
import json
from pathlib import Path
import re
import sys
import tomllib
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
MARKER = "<!-- release-review-required -->"
DRAFT_NOTICE = "> **Draft:** Review against the latest published stable release before publication."
MARKETSTORE_VERSION_LABEL = re.compile(r"\bmarket[\s-]*store[\s-]+v[0-9]+\b", re.I)
STABLE_TAG = re.compile(r"v[0-9]+\.[0-9]+\.[0-9]+")
LINK = re.compile(r"(?<!!)\[[^\]\n]+\]\(([^\s)]+)\)")


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nav_entries(entries):
    for entry in entries:
        require(isinstance(entry, dict) and len(entry) == 1, "Invalid navigation entry")
        value = next(iter(entry.values()))
        if isinstance(value, list):
            yield from nav_entries(value)
        else:
            require(isinstance(value, str), "Invalid navigation destination")
            yield value


def validate(root, latest=None):
    config = tomllib.loads((root / "zensical.toml").read_text(encoding="utf-8"))["project"]
    require(config.get("docs_dir") == "documentation", "Only documentation/ may be published")
    require(config.get("site_dir") == "documentation-site", "Unexpected site output directory")
    docs = root / "documentation"
    require(docs.is_dir() and not docs.is_symlink(), "Invalid documentation directory")
    require(not any(p.is_symlink() for p in docs.rglob("*")), "Symlinks are not allowed")
    pages = {p.relative_to(docs).as_posix() for p in docs.rglob("*.md")}
    nav = list(nav_entries(config["nav"]))
    require(len(nav) == len(set(nav)), "Duplicate navigation entries")
    require(set(nav) == pages, f"Navigation mismatch: missing={pages - set(nav)}, extra={set(nav) - pages}")
    require(not MARKETSTORE_VERSION_LABEL.search(str(config["nav"])),
            "Use MarketStore without an internal format version in navigation")
    pending = []
    for name in sorted(pages):
        content = (docs / name).read_text(encoding="utf-8")
        require(content.startswith("# "), f"Missing page title: {name}")
        require(not MARKETSTORE_VERSION_LABEL.search(content),
                f"Use MarketStore without an internal format version: {name}")
        if MARKER in content or DRAFT_NOTICE in content:
            pending.append(name)
        for link in LINK.findall(content):
            parsed = urlsplit(link)
            if parsed.scheme or parsed.netloc or not parsed.path:
                continue
            target = (docs / name).parent / unquote(parsed.path)
            require(target.resolve().is_relative_to(docs.resolve()), f"Link escapes public docs: {name}: {link}")
            require(target.exists(), f"Broken local link: {name}: {link}")
    scope = (docs / "release-scope.md").read_text(encoding="utf-8")
    versions = re.findall(r"^Documented release: \*\*([^*\n]+)\*\*$", scope, re.M)
    statuses = re.findall(r"^Review status: \*\*([^*\n]+)\*\*$", scope, re.M)
    require(len(versions) == 1 and len(statuses) == 1, "Release scope must declare exactly one version and review status")
    version, status = versions[0], statuses[0]
    require(version == "UNASSIGNED" or STABLE_TAG.fullmatch(version), "Release scope must use an exact stable version")
    require(status in ("Draft", "Reviewed"), "Invalid review status")
    expected_title = "MarketForge Suite" if version == "UNASSIGNED" else f"MarketForge Suite {version}"
    require(config.get("site_name") == expected_title, "Website title does not match the documented release")
    if status == "Reviewed":
        require(STABLE_TAG.fullmatch(version), "Reviewed documentation requires a stable release tag")
        require(not pending, f"Unreviewed pages: {', '.join(pending)}")
    if latest is not None:
        require(isinstance(latest, dict), "Invalid GitHub release response")
        require(latest.get("draft") is False and latest.get("prerelease") is False, "GitHub release is not stable")
        require(isinstance(latest.get("published_at"), str) and latest["published_at"], "GitHub release is not published")
        tag = latest.get("tag_name")
        require(isinstance(tag, str) and STABLE_TAG.fullmatch(tag), "GitHub release does not have a stable tag")
        require(status == "Reviewed", "Documentation is not reviewed; publication refused")
        require(version == tag, f"Documentation targets {version}, but latest stable release is {tag}")
    print(f"Validated {len(pages)} pages; release={version}; status={status}; pending={len(pending)}", file=sys.stderr)
    return version


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--latest-release-json", type=Path, help="Require a reviewed handbook for the latest GitHub Release")
    parser.add_argument("--print-version", action="store_true", help="Print the validated documentation version")
    args = parser.parse_args()
    try:
        latest = json.loads(args.latest_release_json.read_text(encoding="utf-8")) if args.latest_release_json else None
        if args.latest_release_json:
            require(latest is not None, "Missing latest stable release")
        version = validate(ROOT, latest)
    except (OSError, ValueError, KeyError) as exc:
        parser.exit(1, f"Documentation validation failed: {exc}\n")
    if args.print_version:
        print(version)


if __name__ == "__main__":
    main()
