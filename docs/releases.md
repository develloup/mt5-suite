# MarketForge Suite Release Lifecycle

`suite.json` is the maintained source for Suite version, component repositories, build profiles, runner settings and optional verification parameters. The Suite controller resolves symbolic refs into immutable commit SHAs and writes a lock shared by Python, C++, DSL and distribution jobs.

## Release candidates

Use a candidate version such as `v1.0.0-rc1`, commit manifest and tooling changes, then run **Build Suite** manually. Local contract tests run before expensive CI jobs. The build verifies checkout SHAs, produces Python/native/installer/DSL assets and collects results only when all required matrix cells report the same lock and Suite version.

Successful candidate metadata is recorded under the `marketforge-candidates` branch. Candidate artifacts in GitHub Actions have a finite retention period; the metadata alone cannot recover expired validated wheelhouse bytes. Candidate content changes require a new candidate baseline rather than overwriting a successful one.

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
