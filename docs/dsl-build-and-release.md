# DSL Configuration Build and Release

The Suite builds **PISL and ORSL as authoritative configuration sources** and publishes the resulting YAML configurations as an additional, versioned release asset. Existing pipeline, orchestrator and simulator engines continue to consume YAML. No runtime engine changes are required.

## Source inputs and release lock

`suite.json` declares the `dsl_sources` repositories (`mt5-models` and `mt5-orchestrations`) alongside the Python and C++ components. `marketforge.py` resolves symbolic references to full commits and incorporates them into the Suite lock. The build verifies each checkout against its pinned commit before compiling configurations. `SUITE_READ_TOKEN` supplies read access to private source repositories in CI.

## Build pipeline

The `dsl` job in `.github/workflows/build-suite.yml` runs after the validated Python base build. It uses the Suite's prevalidated Python wheels and compiler distributions, runs the repository-level parity checks and loader/reference validation, compiles PISL/ORSL sources, and packages the 32 generated YAML configurations (six models, two modelsets and 24 orchestration configurations).

`tools/validate_dsl_release.py` coordinates the PISL/ORSL checks and exports. `tools/run_dsl_release.py` verifies the pinned checkouts and starts the locked build. `tools/package_dsl_release.py` produces and validates a deterministic archive with fixed order and timestamps.

```bash
python -I tools/validate_dsl_release.py \
  --models-root ../mt5-models \
  --orchestrations-root ../mt5-orchestrations \
  --output-dir /tmp/marketforge-dsl-check
```

The output directory must not exist. The individual model and orchestration tools support `check` (strict YAML-reference parity) and `build`/`export` (fresh generated artifacts). The release build performs reference checks before packaging; it never overwrites repository YAML inputs.

## Archive layout and integrity

The DSL release archive contains the generated YAML hierarchy, one export manifest per repository and a common `dsl-release-manifest.json`. The archive has **35 entries**: 32 YAML files and three manifests. Manifests bind source paths, generated targets and SHA-256 hashes. The same archive is checked after packaging, during Suite artifact collection and before stable-release staging.

Validation rejects unexpected or duplicate archive entries, unsafe ZIP paths, invalid manifests, changed YAML or manifest hashes, missing files and oversized decompressed entries. Archive integrity is verified independently of the generating checkout.

## Suite release boundaries

The release controller includes the versioned DSL configuration ZIP among its required assets. A stable release cannot be staged without this artifact and its integrity checks. Source pins and output manifests are retained in the release provenance contract. The Windows and Linux installers are unchanged; the DSL bundle is published as a separate downloadable asset.

See [DSL runtime and provenance](dsl-runtime-and-provenance.md), [DSL rebuild verification](dsl-rebuild-verification.md), and [Releases](releases.md).
