# Suite verification and diagnostics

## Verification layers

Qualification is cumulative. A local unit-test pass, successful compiler
invocation, validated installer package and a manually accepted installation
are different types of evidence.

| Layer | Checks and evidence |
| --- | --- |
| Suite contracts | Manifest, source lock, release/transport, package construction, platform and documentation contracts |
| Python | Required matrix cells, installed first-party distributions, dependency/entry point checks, environment identity |
| Native | Component CTest, selected simulator core contracts, dependency and ABI checks, relocated runtime and SDK consumers |
| Packaging | Required payload inventory, version/lock/asset identities, runtime/SDK/Python artifacts, license evidence |
| Installed runtime | Fresh install, native-only launch, managed Python, GUI/CLI, synthetic data and native replay, supported upgrade, reinstall and removal |
| Manual acceptance | Visual behavior, desktop integration, actual user paths and release artifact acceptance |
| Publication | Complete asset set, evidence/approval, private content exclusion, license/source review, release identity |

No test layer authorizes distribution of private model/DSL data.
See [release lifecycle](releases.md) and [publication boundary](dsl-build-and-release.md).

## Local and CI contract tests

From the repository root:

```bash
python -I tools/marketforge.py validate
python -I -m unittest discover -s tests -v
python -I -m unittest discover -s tests -p installer_integration.py -v
python -I -m unittest discover -s tests -p release_integration.py -v
python tools/check_documentation.py
```

Run platform-specific fixture integrations on their supported platform:
the reusable [Suite Preflight](../.github/workflows/suite-preflight.yml)
runs the general contracts and installer fixtures on both configured
runners, and release fixture integration on Linux. A consumer workflow
may acknowledge that the controller already ran the gate rather than
repeat it. These tests are not hosted full source builds.

The [C++](cpp-build.md) and [Python](python-build.md) guides describe
their independent build/runtime gates.

## Installer qualification

`tools/check_installation.py` validates installer metadata and, with
`--execute`, exercises actual installation. It is called by the
verify-release job with exact locked installers. System installation and
removal are destructive to the target installation and must run on
disposable qualified machines, never against the maintainer's active
workspace/market data.

| Area | Expected evidence |
| --- | --- |
| Payload and version | Actual installed bytes and version match verified packaging evidence |
| Native-only | Simulator and native dependencies launch without Python |
| GUI | Real main-window startup probe; Qt platform and Windows native style/PE subsystem |
| Workspace | Fresh disposable root, no inherited development directory used, no automatic market-data downloads |
| Backend selection | Four separated inference families and correct library identity |
| Python setup | Version/profile-specific environment and matching package versions, doctor/report |
| Installer re-run | Reinstall and replacement preserve user files, version metadata and shortcuts |
| Upgrade | Only when manifest verification.upgrade_from explicitly selects available previous release |
| Removal | Intended installation removed; user data and unrelated installations preserved |
| SDK | Installed or relocated external consumer builds, module ABI, examples and replay |

The actual qualification commands and results are the evidence, not a
claim that every possible OS, dependency or data provider is tested.
The setup report must confirm the target environment and installer
digest. On Linux the installed GUI qualification uses a disposable X11
display; on Windows manual real desktop acceptance remains necessary.

## Installed application integration contracts

### MarketStore and Data Manager

The installed tests create small synthetic data in a disposable workspace,
rather than reading an existing production store or downloading real
provider history. The integration checks prepared tick/candle conversion,
coverage, a native reader/simulator round trip and consistency across
Python/C++ consumers. The Data Manager probe opens its actual application
window with the expected platform plugin, exercises coverage refresh and
store conversion and verifies the icon/shortcut contract. Inspect
`tools/check_data_manager.py` and the installed verification driver for
the actual cases.

### Runtime identity and bundled downloader

Node archive identity, installed executable, version, runtime metadata,
frozen npm graph, production packages, CLI version/help and the inventory
of installed files and licenses must match the lock and packaged evidence.
The managed downloader qualification verifies the actual installed
execution path with controlled fixtures and validates that it does not
use an unrelated global PATH/Node/npm toolchain. Network availability
or live provider prices are not required for deterministic qualification.

### Terminal and CLI dispatch

Check selection of the exact installed release/profile venv, resolved data
root, retained valid system search paths and rejection of incompatible
inherited environments. Verify every installed console entry point and
native command through the actual launcher, including native version/path
diagnostics and bundled downloader resolution. Verify both invocation
inside the Terminal and supported direct invocation; a successful import
in a developer venv is not enough.

On Windows the Data Manager shortcut must have the proper windowed launch
contract, and native Simulator shortcuts must target the direct GUI binary.
Check launcher registration/removal and version-specific activation.
Use the actual fixture and GUI window evidence, not screenshots of a
different local installation.

### SDK and developer terminal

Checks compile examples only against the relocated released headers,
CMake targets and compatible compiler environment, not producer trees.
Validate the exported Program API of both EA and indicator modules and
the native inference contract for each family, then test host replay.
On Windows verify the installed Developer Terminal discovers MSVC, sets
the actual SDK context and preserves intended managed venv/bin ordering.
Do not modify the packaged examples in place when probing a deployed SDK;
use writable copied example projects. SDK package docs are stored in
[maintenance/sdk.md](sdk.md) and copied as README at assembly.

## Diagnosing a failed build or installed Windows run

Start at the earliest failed job. Preserve the exact release ID, commit,
lock hash, runner, matrix cell, package identity and first diagnostic.
Do not resolve a new lock simply to reproduce a previously frozen RC.

| Failure | First check |
| --- | --- |
| Before source checkout | Manifest/runner plan and read credential access |
| Before native compile | Complete compiler pair, pinned Qt/vcpkg, backend dependency identity |
| Python cell | Selected interpreter/profile, dependency resolution, environment identity and disk usage |
| Bundle retrieval | Numeric release ID, frozen lock and verified asset digest |
| Installer startup | Payload/library closure, platform plugin and program path |
| Managed Python/CLI | Installed release-marker identity, interpreter/profile and direct launch |
| Missing output | Actual installer verification/assembly report, output path, space and process status |
| Upgrade only | Exact prior release, versioned install and registered data root |

[Diagnose Windows Installation](../.github/workflows/diagnose-windows-installation.yml)
can retrieve the installer for an identified release without rebuilding
the whole candidate. It takes the diagnostic mode (native or upgrade),
numeric release ID, exact version, frozen Suite commit, lock SHA-256,
runner and tool Python. Use the actual immutable release identity. The
workflow reads the existing draft or release; it is not a promotion or
new release asset publisher.

Do not treat a diagnosis run as approval of a different candidate.
If a candidate must change to correct a defect, select a new baseline.

## Manual acceptance and final review

On each supported platform, use the actual packaged installer and a
disposable test profile. Check visual GUI appearance and integration,
desktop/start-menu launch, native-only operation, selected data directory,
managed setup, basic data processing and simulator workflow, SDK development
entry points and preservation of user data. Check all intended inference
backend contracts with appropriate neutral test inputs. Record missing
manual/hardware-dependent checks rather than silently marking them passed.

Before approval, inspect all required artifact identities and check that
the public asset set contains no confidential configuration, model,
query, private-derived artifact or leaking manifests/logs. Check notices,
redistributed materials and source obligations under the actual licenses.
Then accept only the exact evidence digest in [Approve RC](releases.md).
