# Python Distributions

MarketForge Suite builds and distributes five first-party Python packages: `mt5-trading-common`, `mt5-trading-models`, `mt5-trading-pipeline`, `mt5-trading-research`, and `mt5-trading-orchestrator`. The `base` and `full` profiles include the first-party packages; the `full` profile enables the explicitly declared optional dependencies.

## Build contract

The source repositories and their pinned commits come from `suite.json` and the generated Suite lock. `tools/python_build_plan.py` inspects real project metadata to determine an install/build order satisfying first-party dependencies. The Suite prepares version-compatible metadata for supported Python versions 3.12–3.14; internal requirements are pinned to the matching Suite version. All packages use the existing first-party build configuration and published CLI entry points.

Models is a separate **runtime library**, not merely an offline collection of YAML files. Model definitions and orchestration configuration sources also live in `mt5-models` and `mt5-orchestrations`, which are pinned separately for the DSL release.

## Verification

`tools/validate_python_suite.py` builds distribution artifacts, installs dependencies in order and checks fresh-runtime/offline installation, entry points, package metadata and version reports. Runtime dependency resolution and provenance are recorded; a missing required wheel is a build failure. The Linux base wheelhouse also feeds the offline DSL compiler build; see [DSL runtime and provenance](dsl-runtime-and-provenance.md).

Use `python -I -m unittest discover -s tests -v` to run the Suite's contract tests locally. These tests do not replace a full cross-platform CI build.

## Component-owned dependency metadata

For new baselines, `python.profile_source` is `component`. The Suite manifest
selects source revisions and the base/full matrix, not individual extras.
Each Python component declares its own `requires-python`, dependencies and
`full` extra (which may be empty). Base selects no extra; full selects only
`full`. Platform-specific requirements belong in component PEP 508 markers.
Development and other opt-in extras are not selected implicitly.

During freeze, the controller reads `pyproject.toml` from each resolved commit
using the source read token, validates the requested Python minors and the
static dependency declarations, and records the metadata and normalized
source SHA-256 in the lock. Checkout preparation checks that metadata again
before applying release versioning. The component's `requires-python` is
preserved. Internal Suite distribution versions are still pinned to the
release version by the version adapter. External dependency resolution and
wheel availability are verified in the target build cells, not by this
metadata preflight. Existing historical locks without `profile_source` retain
their recorded extra selection.

The current component full profile excludes the explicit `mt5` and `histdata`
extras; enabling either in the release requires a component metadata change,
not a Suite override.
