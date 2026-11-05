# Suite Installation and Release Verification

MarketForge validates the distributable outputs **after** component builds, not only the individual source trees. Verification runs use the runner labels declared in `suite.json`; only the bootstrap configuration reader requires a default GitHub-hosted runner before the manifest can be parsed.

## Build and install checks

The suite controller requires successful Python and C++ matrix results, consistent Suite versions and matching lock digests. It packages Windows and Linux installer artifacts from the validated outputs, then verifies installation, CLI startup, runtime dependencies, native binaries, and uninstall paths on fresh runner environments. Tooling errors and missing artifacts fail the release gate.

## Upgrades

`verification.upgrade_from` in `suite.json` selects an optional previous release for an actual upgrade test. Without a configured prior version the workflow must not claim an upgrade was tested. When configured, the installer path verifies the upgrade and associated program/runtime identities.

## Provenance and publish checks

The Suite assembly retains `suite.lock.json`, dependency/version reports, `SHA256SUMS.json` and the artifacts needed by the stable release. The separate DSL release must pass its ZIP integrity and build-attestation checks before staging. See [DSL configuration build](dsl-build-and-release.md), [DSL runtime and provenance](dsl-runtime-and-provenance.md), and [Releases](releases.md).

## Local contract tests

```bash
python -I tools/marketforge.py validate
python -I -m unittest discover -s tests -v
```

The full hosted-runner validation requires the selected GitHub Actions workflow; local tests cannot claim Windows installer or published-release coverage.
