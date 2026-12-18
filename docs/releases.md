# MarketForge Suite Release Lifecycle

`suite.json` is the maintained source for Suite version, component repositories, build profiles, runner settings and optional verification parameters. The Suite controller resolves symbolic refs into immutable commit SHAs and writes a lock shared by Python, C++, DSL and distribution jobs.

## Release candidates

For the next cycle, see [v1.1.0 release preparation](v1.1.0-release-plan.md).

Use **Prepare Next Release** on the default branch to compute the next candidate
from the latest published stable Suite release (numeric version ordering, not
publication date). The workflow checks the stable tag and its immutable Suite
promotion receipt and manifest. It never uses an unpublished RC as a stable
base. A malformed or missing receipt is an error, not a reason to fall back
silently to an older release.

| Increment | Example (latest stable v1.0.0) |
| --- | --- |
| patch | v1.0.1-rc1 |
| minor | v1.1.0-rc1 |
| major | v2.0.0-rc1 |
| rc | v1.1.0-rc1 → v1.1.0-rc2 |

The default is a dry run. Enable `apply` to create a manifest-only pull request
on a new preparation branch; merge it before running **Build Suite** manually.
The repository must permit GitHub Actions to create pull requests. The job
does not publish a release or create a candidate lock. An existing preparation
branch is not overwritten; review the associated branch/PR first. If PR creation
fails after the push, open the PR from the existing preparation branch manually.

An open cycle cannot be replaced with a different cycle or reset to RC1.
Preparing the same unchanged RC1 is a no-op (including the already prepared
v1.1.0-rc1). Use `rc` to advance an open cycle, also after a failed build.
Existing release tags, draft releases and recorded target RCs are rejected.
The latest stable release is also set as `verification.upgrade_from`.

Local equivalent (requires authenticated GitHub CLI access to the Suite):

```bash
python -I tools/next_release.py --repository OWNER/mt5-suite --bump minor
python -I tools/next_release.py --repository OWNER/mt5-suite --bump minor --write
```

`--base v1.0.0` optionally asserts the expected published stable version; it
cannot override release history. The local tool changes only the maintained
manifest with `--write`; commit it before Build Suite. Version preparation
uses the standard Suite release recipe (`suite.json` in the published tag),
not an arbitrary historical maintenance branch.

Use the prepared candidate version, commit manifest and tooling changes,
then run **Build Suite** manually. Local contract tests run before expensive CI jobs. The build verifies checkout SHAs, produces Python/native/installer/DSL assets and collects results only when all required matrix cells report the same lock and Suite version.

With **record_candidate=false** (default), Build Suite qualifies and retains artifacts without recording the baseline. Enable **record_candidate=true** explicitly after trial qualification and visual acceptance, and supply the successful trial run ID as `approved_run_id`. Successful candidate metadata is recorded under the `marketforge-candidates` branch. Candidate artifacts in GitHub Actions have a finite retention period; the metadata alone cannot recover expired validated wheelhouse bytes. Candidate content changes require a new candidate baseline rather than overwriting a successful one.

## Stable promotion

Run **Release Suite** for a successful candidate baseline. The controller reconstructs the stable version without the prerelease suffix, validates source/lock/tooling identity, rebuilds and verifies deliverables, and stages the GitHub Release assets. The approved Suite version is injected into Python distribution metadata and native binaries; native ABI versions and CMake package compatibility numbers remain separate contracts.

The stable release includes installable Python packages, Linux/Windows native deliverables, installer assets, checksums and the versioned DSL configuration ZIP plus its Python runtime provenance and build attestation. The release controller verifies these files before publication. Stable publication is a separate, manual action; ordinary build workflows do not publish stable releases.

## Credentials and repository access

The Suite uses `SUITE_READ_TOKEN` to access private component repositories. Release publishing uses the configured GitHub token/permissions and the repository-specific release credential. Keep secrets in GitHub Actions rather than source or manifests. `suite.json` pins source repositories, including `mt5-models` and `mt5-orchestrations` for the DSL build.

## Local checks

```bash
python -I tools/marketforge.py validate
python -I -m unittest discover -s tests -v
```

For a local locked build, use `tools/marketforge.py freeze` followed by the appropriate `prepare` and validation commands. See [Python distributions](python-packages.md), [C++ CI](cpp-build.md), [DSL configuration build](dsl-build-and-release.md), and [Installers](distribution.md).

## Rebuilding a published DSL release

The independent rebuild verifies a published DSL ZIP against the pinned Suite lock and matching compiler/runtime provenance. Use [DSL rebuild verification](dsl-rebuild-verification.md). It requires the original validated wheels, retained or archived separately from the stable release.
