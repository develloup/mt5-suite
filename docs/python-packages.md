# Python Distributions

MarketForge Suite builds and distributes five first-party Python packages: `mt5-trading-common`, `mt5-trading-models`, `mt5-trading-pipeline`, `mt5-trading-research`, and `mt5-trading-orchestrator`. The `base` and `full` profiles include the first-party packages; the `full` profile enables the explicitly declared optional dependencies.

## Build contract

The source repositories and their pinned commits come from `suite.json` and the generated Suite lock. `tools/python_build_plan.py` inspects real project metadata to determine an install/build order satisfying first-party dependencies. The Suite prepares version-compatible metadata for supported Python versions 3.12–3.14; internal requirements are pinned to the matching Suite version. All packages use the existing first-party build configuration and published CLI entry points.

Models is a separate **runtime library**, not merely an offline collection of YAML files. Model definitions and orchestration configuration sources also live in `mt5-models` and `mt5-orchestrations`, which are pinned separately for the DSL release.

## Verification

`tools/validate_python_suite.py` builds distribution artifacts, installs dependencies in order and checks fresh-runtime/offline installation, entry points, package metadata and version reports. Runtime dependency resolution and provenance are recorded; a missing required wheel is a build failure. The Linux base wheelhouse also feeds the offline DSL compiler build; see [DSL runtime and provenance](dsl-runtime-and-provenance.md).

Use `python -I -m unittest discover -s tests -v` to run the Suite's contract tests locally. These tests do not replace a full cross-platform CI build.
