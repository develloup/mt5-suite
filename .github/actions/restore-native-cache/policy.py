"""Fail closed on cache transport failures; allow a positively confirmed first build.

Only consulted after all restore attempts fail. GitHub's restore action otherwise
turns several download errors into an ordinary cache miss. No third-party modules.
"""
import json
import os
from pathlib import Path
import shutil
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


def read_page(url, token):
    request = Request(url, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "mt5-suite-native-cache-policy",
    })
    for attempt in range(3):
        try:
            with urlopen(request, timeout=20) as response:
                data = json.load(response)
            if not isinstance(data, dict) or not isinstance(data.get("actions_caches"), list):
                raise RuntimeError("Invalid cache inventory response; refusing to assume cache absence")
            return data["actions_caches"]
        except HTTPError as exc:
            if exc.code not in (408, 429, 500, 502, 503, 504) or attempt == 2:
                raise RuntimeError(f"Cache inventory HTTP {exc.code}; check GITHUB_TOKEN actions: read permission and GitHub service status") from exc
        except (URLError, TimeoutError, OSError) as exc:
            if attempt == 2:
                raise RuntimeError("Cache inventory unavailable after 3 attempts; refusing an expensive automatic rebuild") from exc
        time.sleep(2 * (attempt + 1))
    raise AssertionError("unreachable")


def accessible_refs(env):
    # Cache scope: current ref, PR base, and repository default branch.
    event = json.loads(Path(env["GITHUB_EVENT_PATH"]).read_text(encoding="utf-8"))
    default = event["repository"]["default_branch"]
    refs = [env["GITHUB_REF"], "refs/heads/" + default]
    if env.get("GITHUB_BASE_REF"):
        refs.append("refs/heads/" + env["GITHUB_BASE_REF"])
    return list(dict.fromkeys(refs))


def existing_cache(env):
    token = env.get("CACHE_TOKEN", "")
    if not token:
        raise RuntimeError("Missing cache inventory token; GITHUB_TOKEN needs actions: read")
    keys = [env["CACHE_PRIMARY_KEY"], *env["CACHE_RESTORE_KEYS"].splitlines()]
    keys = list(dict.fromkeys(key.strip() for key in keys if key.strip()))
    endpoint = env.get("GITHUB_API_URL", "https://api.github.com").rstrip("/")
    endpoint += "/repos/" + env["GITHUB_REPOSITORY"] + "/actions/caches?"
    for ref in accessible_refs(env):
        for key in keys:
            # REST key matching also accepts prefixes, just like restore keys.
            for page in range(1, 101):
                rows = read_page(endpoint + urlencode({"ref": ref, "key": key,
                    "per_page": 100, "page": page}), token)
                for row in rows:
                    if not isinstance(row, dict) or not isinstance(row.get("key"), str):
                        raise RuntimeError("Invalid cache inventory entry")
                    if row.get("ref") == ref and row["key"].startswith(key):
                        return row["key"]
                if len(rows) < 100:
                    break
            else:
                raise RuntimeError("Cache inventory pagination limit reached; absence is unconfirmed")
    return None


def guard(env):
    matched = env.get("CACHE_MATCHED_KEY", "")
    if matched:
        return "restored", f"Native dependency cache restored: {matched}"
    found = existing_cache(env)
    if found:
        raise RuntimeError(
            f"Native cache exists ({found}) but could not be restored after 3 attempts. "
            "Stopping before vcpkg to avoid a long automatic rebuild. "
            "Inspect restore warnings (for example 'Egress is over the account limit') "
            "and rerun after the cache service recovers. If the cache is incompatible "
            "or corrupt, remove that cache in GitHub Actions before retrying.")
    # A failed extraction may have left partial files. Never reuse or save those.
    directory = Path(env["CACHE_DIRECTORY"])
    if directory.exists():
        shutil.rmtree(directory)
    return "cold", "No matching native cache in accessible refs; allowing initial dependency build."


def main():
    try:
        state, message = guard(os.environ)
        print(message)
        with Path(os.environ["GITHUB_OUTPUT"]).open("a", encoding="utf-8") as output:
            output.write(f"ready=true\nstate={state}\n")
    except Exception as exc:
        # Avoid raw HTTP response bodies or authentication headers in diagnostics.
        message = str(exc).replace("%", "%25").replace("\r", "%0D").replace("\n", "%0A")
        print("::error::" + message)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
