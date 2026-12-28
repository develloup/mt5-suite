# MarketForge Suite (`mt5-suite`)

**User handbook:** [MarketForge Suite documentation](https://develloup.github.io/mt5-suite/)
(after the first reviewed publication). The handbook documents the latest
published stable release, not the current development branch.

See [documentation maintenance](docs/documentation.md) for local preview,
review and GitHub Pages publication.

MarketForge Suite orchestrates reproducible cross-platform releases of the MT5 trading stack. It pins the Python, C++ and DSL configuration sources to a common Suite version, builds and validates the resulting packages, and publishes Linux/Windows deliverables and independently verifiable PISL/ORSL configuration artifacts.

The repository is a **build and release controller**, not a market-data runtime or trading engine. Existing package, CLI and runtime APIs remain in their respective component repositories.

## Configuration and immutable source selection

`suite.json` is the maintained source of Suite version, component repository references, Python profiles, runner definitions, native build settings, DSL source repositories and verification options. `tools/marketforge.py` resolves references to commit SHAs and produces a lock. Every component checkout is validated against the lock before a build. The `SUITE_READ_TOKEN` secret supplies read access to private dependencies.

A candidate version looks like `v1.0.0-rc1`; a stable release drops the prerelease suffix. A successful candidate baseline is preserved in `marketforge-candidates`, while binary Actions artifacts follow GitHub retention limits. A different source baseline requires a new candidate.

## GitHub Actions workflows

| Workflow | Location | Purpose |
|---|---|---|
| Build Suite | `.github/workflows/build-suite.yml` | Lock sources, run component builds, DSL generation, installer packaging and release-asset validation |
| Build Python | `.github/workflows/build-python.yml` | Validate Python 3.12–3.14 on Linux and Windows, in base/full profiles |
| Build C++ | `.github/workflows/build-cpp.yml` | Native toolchains and integration checks on Linux and Windows |
| Release Suite | `.github/workflows/release-suite.yml` | Promote a successful candidate and publish stable assets |
| Rebuild Published DSL Release | `.github/workflows/rebuild-dsl-release.yml` | Independently regenerate and compare published DSL artifacts |
| Read Suite Configuration | `.github/workflows/read-suite.yml` | Read selected manifest and configure the runner matrices |

Public workflows run on explicit dispatch/reuse rather than starting a paid build on every push. The bootstrap configuration reader needs a default runner before `suite.json` can be read; subsequent jobs honor configured runner settings.

## Build outputs

The Python distributions include Common, Models, Pipeline, Research and Orchestrator. The native build includes simulator, inference, EA components and shared C++ libraries as configured in the Suite manifest. Component versions and metadata are injected only into disposable build checkouts; public ABI and CMake compatibility contracts are not replaced by the Suite version.

The release produces Python wheels/sdists, native executables/libraries, Linux and Windows installers, diagnostics and checksums. The DSL job compiles source-pinned PISL/ORSL into **32 YAML configurations** and packages them with three manifests in a deterministic ZIP; a runtime report and hash-bound build attestation are released alongside it. The DSL build uses a minimized, validated offline wheelhouse and verifies inputs and outputs at build, assembly and release stages.

See [Python distributions](docs/python-packages.md), [C++ build](docs/cpp-build.md), [Distribution](docs/distribution.md), and [DSL configuration build](docs/dsl-build-and-release.md).

## Run local validation

Python 3.12 or later is sufficient for the Suite's local tooling and unit tests:

```bash
python -I tools/marketforge.py validate
python -I -m unittest discover -s tests -v
```

For a locked component build, commit Suite changes first, then resolve the manifest:

```bash
python -I tools/marketforge.py freeze
```

Check out repositories at the lock-specified paths and SHAs, then prepare/validate the selected toolchain:

```bash
python -I tools/marketforge.py prepare --scope python
python -I tools/validate_python_suite.py --profile base --output validation/local-base
```

For native builds, run `prepare --scope cpp` and `tools/build_cpp_suite.py build` with the documented C++ toolchain. The preparation process does not modify original component repositories; use fresh output directories.

## DSL configuration validation and reproducibility

```bash
python -I tools/validate_dsl_release.py \
  --models-root ../mt5-models \
  --orchestrations-root ../mt5-orchestrations \
  --output-dir /tmp/marketforge-dsl-check
```

The inputs require installed compiler packages and pinned model/orchestration checkouts. The release controller additionally checks SHA-256 integrity for manifests, YAML and the ZIP; it binds compiler, source and runtime identities in an attestation. A manual independent rebuild can verify published artifacts while the exact original validated wheelhouse is still available.

Read [DSL runtime and provenance](docs/dsl-runtime-and-provenance.md) and [DSL rebuild verification](docs/dsl-rebuild-verification.md) before operating the release/rebuild workflows.

## Release and installation

Run **Build Suite** for trial release-candidate qualification (record_candidate=false). After successful hosted tests and visual acceptance, run it with record_candidate=true and approved_run_id set to the successful trial run ID to record the immutable candidate. Use **Release Suite** only for intended stable promotion. Installer validation includes fresh installation, reinstall and removal; an upgrade test is performed only when `verification.upgrade_from` identifies a previous release.

See [Release lifecycle](docs/releases.md) and [Verification](docs/verification.md). A source lock fixes checked-out code, but byte-identical native binaries across changing hosted toolchains are not guaranteed; the DSL ZIP has a dedicated deterministic rebuild contract.

### Optional external runtimes

Component metadata may declare external tools under `tool.marketforge.external-runtime`.
The frozen Suite lock retains these declarations. The installed Python setup `doctor`
reports whether the declared commands are on PATH; it does not install or execute them
or verify npm package availability. Python wheelhouses remain offline-installable, but
external download tools and their packages are not bundled by this release.

Native dependency caching uses a version-independent fingerprint of the pinned
vcpkg baseline, manifest, overlay triplets and measured toolchain/runner.
The v3 cache prefix remains a migration fallback; vcpkg itself selects matching
package ABI entries. Cache restoration never authorizes reuse of MarketForge
binaries or release evidence across RCs. Native builds and tests still run.

Linux native builds also use a bounded (1 GiB) ccache compiler cache, keyed by
the native dependency identity. Ccache checks compiler content and compilation
inputs; no relaxed hashing or version stripping is enabled. Linking, installation,
packaging and qualification still run. Windows remains on the existing native
build path. Cache statistics are printed even after failed builds.

## License

Copyright (c) 2026 Develloup.

The independently authored, project-owned toolchain code and documentation
are licensed under the [GNU General Public License, version 3 or later](LICENSE)
(`GPL-3.0-or-later`). Third-party code, data and assets retain their own terms.
Existing valid license grants are unaffected; see [third-party notices and
licensing scope](THIRD_PARTY_NOTICES.md).

**Publication blocker:** The current DSL release job has not yet been
changed by this licensing patch. Public releases must exclude all existing
private model, pipeline, orchestration and research/query definitions and
their derived artifacts. See the [release boundary](THIRD_PARTY_NOTICES.md)
and track the release-workflow changes independently.
