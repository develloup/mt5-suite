# Python builds and wheelhouses

## Package and profile contract

The Suite packages Common, Models, Pipeline, Research and Orchestrator.
Models is runtime code; project-private model definitions are a separate
kind of input and must not be distributed as part of the toolchain.

`suite.json` declares the supported Python minor versions, base/full
profiles, platforms, tool Python and CPU Torch preference. The
workflow builds the matrix emitted by the manifest plan, not an
independent version list. The current checked-in manifest is authoritative;
the tool interpreter need not be the same as the matrix interpreter.

For new baselines, `python.profile_source` is `component`. Each pinned
Python component declares its own `requires-python`, dependencies and
optional `full` extra (which can be empty). Base requests no extra; full
requests only the component-declared full extra. Platform-specific
dependencies use component metadata markers. Other extras such as provider
integrations and development tooling do not become installed merely by
selecting full.

During freeze, the Suite inspects pinned project metadata, validates
selected minors and static dependencies, and records the metadata and
normalized source digest. Preparation rechecks it, preserves
`requires-python` and adapts first-party release versions and requirements.
Historical locks retain their recorded metadata contracts. The same metadata
freeze also supplies the component-owned external downloader requirement
(see [bundled Node and Dukascopy CLI](distribution.md#bundled-node-and-dukascopy-cli)).
The Suite provisions the runtime; it does not maintain a second npm package
version.

## Build order

`tools/python_build_plan.py` derives a first-party graph from actual
dependency declarations and selected extras. Cycles or unresolved internal
requirements fail the plan. Dependencies are built/installed before their
consumers. Do not maintain a second alphabetical build order in CI.

`tools/validate_python_suite.py` stages wheels and sdists, builds and
installs the selected profile, captures dependency/provenance information,
and verifies a fresh runtime rather than depending on editable producer
checkouts.

## CI steps

| Stage | Contract |
| --- | --- |
| Lock preparation | Validate source SHAs and component-owned metadata |
| Matrix plan | One OS/interpreter/profile cell per required combination |
| Environment setup | Measured interpreter, tool and platform identity |
| Reuse check | Reuse only a verified completed cell for the same lock, or approved cross-RC third-party wheel candidates |
| Build / install | First-party version-matched wheel/sdist build from pinned inputs |
| Runtime validation | Installed entry points, metadata and dependency checks in fresh environment |
| Package transport | Verified cell result for release jobs; standalone checks do not publish binaries |
| Downstream consumption | Packaging consumes validated distributions and evidence, not mutable checkout files |

See [build-python.yml](../.github/workflows/build-python.yml) for exact
step ordering and [CI overview](ci-cd.md) for matrix orchestration.

## Wheelhouse and storage

Hosted runners have bounded disk space. Keep the required build and
validation evidence, but remove transient environments and unnecessary
cache files when no longer needed. `validate_python_suite.py` tracks
disk usage, logs and environment reports.

Use the CPU Torch dependency contract where required; this reduces GPU
dependency weight but does not mean that large packages can always be
omitted. A required wheel must be available for the selected interpreter
and platform. Dependency failures must not be hidden by silently
installing an unrelated package/version.

A matching existing cell may be recovered using its verified release
identity. Cross-RC reuse is limited to checked third-party wheel candidates
with compatible environment and dependency information. Rebuild and
validate the first-party packages for the new version. See
`tools/python_release_bundle.py` and `tools/cross_rc_reuse.py`.

The Linux base build retains the validated wheelhouse used by the current
DSL compiler branch. `tools/minimize_dsl_wheelhouse.py` selects its exact
offline dependency closure; the selected wheel manifest is evidence, not
an alternative runtime specification. That workflow must be separated
from public private-definition publication as described in
[DSL build and provenance](dsl-build-and-release.md).

The end-user installer bundles first-party Python distributions and
managed setup metadata, not necessarily every third-party wheel for every
platform/profile. Managed setup may fetch dependencies under the
validated contract; it must not be confused with the offline CI/compiler
wheelhouse.

## Local authorized validation

From a disposable Suite workspace after freezing and checking out the
locked source paths:

```bash
python -I tools/marketforge.py prepare --scope python
python -I tools/validate_python_suite.py --profile base --output validation/local-base
```

Select a compatible interpreter and new output directory. For profile
specific diagnostics inspect the actual command, source lock, environment
and dependency reports. Use the supported profile change in component
metadata rather than hard-coding extra package installs into the Suite.

The contract tests alone do not install and exercise all downstream
dependencies on Linux and Windows. See [verification](verification.md).

### Component qualification

For new locks with `component_test_policy: common-simulator-v1`, each base
cell executes the complete discovered Common Python pytest suite and the
Simulator Python benchmark contract. The build-only environment installs
Common's own `dev` extra from its built wheel; the runtime wheelhouse is
resolved separately. Common tests run against a pristine export of the
locked source (not the Suite-rewritten packaging metadata). The test Node
binary is staged using the locked runtime checksum. JUnit reports and
locked source identities travel with the release cells and are checked at
assembly and publication. Empty, failed and entirely skipped runs cannot
qualify a cell. Historical locks retain their previous evidence contract.
This policy does not claim complete test execution for other Python
components or every optional platform/configuration.
