# Build and CI/CD overview

## Repository responsibilities

The Suite is a controller for compatible source selection, build orchestration,
package assembly, installation qualification and release publication. The
runtime implementations reside in separate component repositories. Only
authorized maintainers need access to those sources; an installer user
does not need them.

| File / directory | Responsibility |
| --- | --- |
| `suite.json` | Version, component refs, Python matrix, runner and dependency configuration, runtime layout, verification inputs |
| `.marketforge/lock.json` | Resolved immutable baseline, generated locally or recovered from the identified release |
| `tools/marketforge.py` | Manifest validation, freeze, plan, checkout preparation, collection and candidate contracts |
| `.github/actions/prepare-suite/` | Shared baseline preparation in CI |
| `.github/workflows/` | Job orchestration and permission boundaries |
| `tools/` and `packaging/` | Build, validation, artifact transport, installer and SDK tooling |
| `tests/` | Suite contracts and fixture integrations |
| `documentation/` | Stable user handbook; the Pages site never builds maintenance/ |

## Source locking

Every build of a release derives from one resolved Suite commit plus the
exact component and dependency identities. The controller resolves refs to
commit SHAs, inspects pinned Python metadata and records the relevant
manifest selections in the lock. Checkout preparation validates actual
SHAs and metadata against that lock before version stamping. Version stamping
is performed in disposable build checkouts, not developer worktrees.

The release version is used for distribution/version identity. Do not
change a native SDK ABI or CMake compatibility version merely to match
a Suite version. Locked sources and dependency evidence provide
reproducibility of the recipe, not automatic bit-for-bit reproducibility
on changing hosted runner images.

For a local authorized checkout:

```bash
python -I tools/marketforge.py validate
python -I -m unittest discover -s tests -v
python -I tools/marketforge.py freeze
python -I tools/marketforge.py plan
```

Commit the intended Suite state first. Freeze requires access to the
configured sources and may resolve remote dependencies. Before preparation
check out the locked paths and SHAs in an isolated workspace. Do not use
your active production or development source directories for release stamping.

## Workflow inventory

| Workflow | Trigger / contract |
| --- | --- |
| [Read Suite Configuration](../.github/workflows/read-suite.yml) | Reusable; minimal manifest bootstrap on ubuntu-latest, exports configured runners and tool interpreter |
| [Suite Preflight](../.github/workflows/suite-preflight.yml) | Reusable; Suite tests and installer fixture integration on Linux/Windows, release fixture integration on Linux |
| [Build Python](../.github/workflows/build-python.yml) | Manual or reusable; manifest-driven Python/profile/OS matrix |
| [Build C++](../.github/workflows/build-cpp.yml) | Reusable native build; [standalone dispatch](../.github/workflows/build-cpp-standalone.yml) |
| [Build Suite](../.github/workflows/build-suite.yml) | Manual RC build or reusable stable draft build, coordinates packaging and qualification |
| [Approve RC](../.github/workflows/approve-rc.yml) | Manual acceptance of one exact published candidate/evidence identity |
| [Prepare Next Release](../.github/workflows/prepare-next-release.yml) | Manual version plan; dry run by default, optional review PR |
| [Release Suite](../.github/workflows/release-suite.yml) | Manual stable promotion/resume, with explicit credential and evidence gates |
| [Diagnose Windows Installation](../.github/workflows/diagnose-windows-installation.yml) | Read-only retrieval of identified release installer for diagnostic qualification |
| [Rebuild Published DSL Release](../.github/workflows/rebuild-dsl-release.yml) | Manual historical verification, subject to private content boundary |
| [Documentation](../.github/workflows/docs.yml) | Documentation-path push/PR checks; manual Pages deployment after review |

Do not trigger expensive CI builds merely to view documentation. The runner
selection must come from the manifest, except the minimal manifest reader.
The tool Python used for controller scripts is different from the Python
versions of the packaged runtime matrix. Read the actual matrix from the
current manifest; do not infer it from the tool interpreter.

## Build Suite dependency graph

```mermaid
flowchart TD
    Config["Read configuration"] --> Contracts["Suite contracts"]
    Config --> Preflight["Storage preflight"]
    Contracts --> Draft["Draft + frozen lock"]
    Preflight --> Draft
    Draft --> Python["Python matrix"]
    Draft --> Cpp["Native matrix"]
    Python --> DSL["Legacy DSL compilation"]
    Python --> Packages["Platform installer packaging"]
    Cpp --> Packages
    Packages --> Verify["Installed qualification"]
    Python --> Assembly["Assembly / evidence"]
    Cpp --> Assembly
    DSL --> Assembly
    Verify --> Assembly
    Assembly --> RC["RC finalization (RC only)"]
    Assembly --> Stable["Stable publication (Release Suite)"]
```

The diagram shows the current checked-in integration, including the legacy
DSL branch that must be separated before publishing new releases. It
does not imply that private configuration artifacts are permitted in
public releases. See [DSL publication boundary](dsl-build-and-release.md).

## Artifact identity and transport

The Suite build/release workflows use GitHub Release assets as the
transport for validated release cells; they do not depend on generic
Actions upload/download-artifact steps. The numeric draft release ID,
Suite commit, version, lock SHA-256 and expected cell contract are carried
through the jobs. Cell bundles are verified on retrieval and before
assembly. Incomplete drafts are not stable releases.

Standalone Python/C++ builds validate independently, using frozen recipes
passed as workflow outputs. They are not release assets. Native vcpkg and
ccache caches are optimization inputs, not release evidence. Pages uses
its own official Pages artifact transport; that does not reintroduce
generic artifact transport into Suite packaging.

Maintain privileges narrowly: the configured source-read credential grants
read access to the selected private dependencies; release credentials
are needed only for approved release operations. Never log token values,
copy secrets into locks, or put private outputs into public drafts that
will later be exposed. A successful storage API probe is not a quota or
license approval.

## Diagnose failed jobs

Start at the earliest failing job and record its selected lock, platform,
matrix cell and complete diagnostic. Before retrying check:

- Was the correct component ref resolved and source checkout verified?
- Was the manifest bootstrap consistent with the job runner?
- Is the selected toolchain/interpreter available?
- Does the input wheel/native bundle match the frozen release identity?
- Are storage, dependencies, external downloads or runtime checks failing?
- Do not retry an unchanged failing configuration across all matrix cells.

See [Python](python-build.md), [C++](cpp-build.md), [distribution](distribution.md),
[verification](verification.md) and [release lifecycle](releases.md).
