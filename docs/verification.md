# Suite Installation and Release Verification

MarketForge validates the distributable outputs **after** component builds, not only the individual source trees. Verification runs use the runner labels declared in `suite.json`; only the bootstrap configuration reader requires a default GitHub-hosted runner before the manifest can be parsed.

## Build and install checks

The suite controller requires successful Python and C++ matrix results, consistent Suite versions and matching lock digests. It packages Windows and Linux installer artifacts from the validated outputs, then verifies installation, CLI startup, runtime dependencies, native binaries, and uninstall paths on fresh runner environments. Tooling errors and missing artifacts fail the release gate.

### Final installer qualification (MarketForge 1.1)

The installable DEB/NSIS file is identified by its exact SHA-256 in the
packaging report, hosted verification report and final assembly. An inventory
inside the installer binds the installed payload to the packaging report.
It is checked after native-only installation, complete setup, actual reinstall
and upgrade. Packaging, installation and assembly must agree. Old release
recipes without the managed runtime layout keep their historical verification
contract.

The hosted test creates a disposable profile with a space and non-ASCII
character in its path. It checks the unmodified default user-root selection
(`~/.marketforge` on Linux, `%LOCALAPPDATA%/MarketForge` on Windows), an explicit
`MARKETFORGE_HOME` override, and a simulated development tree with inherited
`MT5_ROOT`, `MT5_STORE` and other developer settings. The development tree
and managed user data must be retained. No actual user account or development
workspace is modified by local validation.

The native-only phase skips Python setup, checks public launch targets and
requires a real MainWindow probe. Linux uses both the offscreen plugin and
Xvfb with the shipped XCB plugin; Windows uses the windows platform and
requires the native style (windows11 or windowsvista), GUI subsystem,
and the direct native Simulator Start Menu shortcut. The terminal shortcut
is distinct and the terminal test verifies the activated venv. These are
functional checks, not pixel or subjective visual comparisons. Review the
actual Windows GUI manually before recording RC1.

All four inference families must be loadable with the installed runtime,
and consistent with the selected backend. Conflicting explicit paths and an
unknown backend must be rejected. The LightGBM EA replay must complete
with trades. SDK relocation and standalone consumer validation remain
required for every family.

### Market data independence

Release qualification uses deterministic, disposable synthetic market data,
not live provider downloads or existing user MarketStores. The Data Manager
fixture supplies two valid ticks per M1 bucket and requires exactly four
stored ticks and two candles, refreshed inventory and unchanged native input.
Software failures on valid fixtures remain release-blocking. Missing, sparse
or invalid external market data and provider outages are operational data
quality issues, not release gates. Do not suppress qualification failures
with blanket error handling or weaken production data validation.

## Upgrades

`verification.upgrade_from` in `suite.json` selects an optional previous release for an actual upgrade test. Without a configured prior version the workflow must not claim an upgrade was tested. When configured, the installer path verifies the upgrade and associated program/runtime identities. For managed releases the upgrade starts from a separate fresh profile so an existing current-version venv cannot mask errors. The previous installer digest, old environment marker and pointer, and user data are checked and retained. Linux must remove the old /opt executable when upgrading to /usr; Windows intentionally keeps the previous version registered until its separate uninstall. The downloaded previous installer is not re-uploaded as a validation artifact.

## Provenance and publish checks

The Suite assembly retains `suite.lock.json`, dependency/version reports, `SHA256SUMS.json` and the artifacts needed by the stable release. The separate DSL release must pass its ZIP integrity and build-attestation checks before staging. See [DSL configuration build](dsl-build-and-release.md), [DSL runtime and provenance](dsl-runtime-and-provenance.md), and [Releases](releases.md).

## Local contract tests

```bash
python -I tools/marketforge.py validate
python -I -m unittest discover -s tests -v
```

The full hosted-runner validation requires the selected GitHub Actions workflow; local tests cannot claim Windows installer or published-release coverage.

## RC1 acceptance sequence

1. Merge the component changes and all Suite patches; run the local contract
   tests (including `installer_integration.py` and `release_integration.py`).
2. Run **Build Suite**, manifest `suite.json`, with
   `record_candidate=false` (the default). This performs real hosted
   installation tests and retains artifacts, but neither freezes the RC
   candidate record nor publishes anything.
3. Review both `marketforge-validation-*` artifacts: `installation.json`,
   `installed-binaries.json`, `commands.log` and the Python setup diagnostics.
   Inspect the native backend and developer SDK build evidence.
4. On a disposable Windows VM, install the candidate and visually check the
   Windows theme, icons, menus, menus' scaling and dialog layout, the separate
   terminal/venv and the absence of a console on Simulator startup. Use the
   separate SDK ZIP to check the Visual Studio developer terminal if desired.
   This manual acceptance is not represented as an automated pass.
5. When satisfied, run **Build Suite** with `record_candidate=true` and `approved_run_id` set to the successful trial run ID to record
   the immutable RC. The workflow rejects a changed Suite/module lock before compilation and
   compares Python dependency inventories and native backend provenance before
   recording. The trial must be from the same default-branch commit and its
   `marketforge-trial-approval` artifact must still be retained. This is a
   source/dependency identity check, not a byte-identical rebuild guarantee. Do not select
   **Release Suite** until stable publication
   is intended. If an RC was already recorded, changes to its inputs require
   a new RC number.

## Actions artifact storage

Reusable Suite Python/native build cells expire after three days, except the
Linux tool-Python base cell required by the published DSL rebuild. Standalone
builds and that base cell use the manifest retention. Installer artifacts expire
after seven days. After successful assembly, upload and (when requested) RC
recording, redundant Python/native cell artifacts of the current run are removed
best-effort; their complete contents remain in the assembled Suite artifact.
The original DSL base cell, installers, validation, locks and approval evidence
are retained. Failed builds are not cleaned automatically. The job summary lists
actual artifact sizes and cleanup results. Cleanup does not touch other runs or
release assets. Rerunning individual jobs after cleanup may require a fresh
workflow run. Peak storage still includes the assembled bundle and its inputs;
this policy cannot guarantee that an account quota will accommodate that peak.

### Windows installed development environment (P36)

The Windows installer qualification checks the installed SDK identity, file
inventory and exports, source trees and DLLs in the user directories, all four
inference example variants, Desktop and Start Menu registration, and the
Developer Terminal's selected Python environment and SDK path. A separate
native-only installation uses a custom data root with spaces and Unicode.
The upgrade test first preserves the previous installation, then explicitly
requests `/REMOVEOLD` and verifies that the previous executable and registration
are gone while tracked user files remain intact. These checks are required in
Windows qualification evidence; the Linux evidence contract is unchanged.
The terminal check is noninteractive and does not prove MSVC initialization.

### Windows example selection

The SDK is mandatory regardless of example selection. The installer accepts
`/NOEXAMPLES` to deselect all examples, or independent `/NOEXPERTS`,
`/NOINDICATORS`, `/NOINFERENCES` switches. Combine with `/S /NOPYTHON`
for unattended native-only installation. `/DATAROOT="D:\MarketForge"`
selects the data directory; `/REMOVEOLD` explicitly requests removal of
other registered versions. Existing data is not migrated automatically.

Final Windows qualification exercises no examples and each individual example
component in separate fresh data roots, verifies the mandatory SDK and empty
unselected directories, and checks that user-owned source and DLL files survive
reinstallation and uninstallation. These checks do not require market data.
The Windows installer must be smaller than 2 GiB for release asset upload;
NSIS compilation can impose an earlier size limit.

Windows developer qualification runs the same MSVC discovery and initialization
batch file as the interactive Developer Terminal. The noninteractive `-Check`
probe compiles, links and executes a small x64 C++ program with `/MD` in a
temporary directory. Missing MSVC remains a supported interactive user state,
but cannot satisfy the release runner's `developer_compiler` evidence. Desktop
and Start Menu shortcut targets are inspected through WScript.Shell; this does
not simulate clicking an interactive desktop shortcut.

### Managed workspace isolation

Installed native applications select `MARKETFORGE_HOME`, then the Windows
registration matching the executable installation directory, then the platform
default. An inherited `MT5_ROOT` from a different development workspace does
not redirect the installed application or its dependent data paths. Explicit
CLI workspace arguments remain supported. The custom-data-root qualification
invokes the native executable directly, without a launcher override.

### Common Suite preflight

Before a release draft is prepared, the common Suite contracts run on both
manifest-selected operating systems using the configured tooling interpreter
and exact Suite commit. Standalone Python and C++ builds run the same gate.
Component build matrices retain their own wheel/native qualification; they no
longer repeat the general Suite unit tests per cell. Installer fixture and
release fixture tests run before the expensive component builds as well as
existing release-specific checks. A failed gate blocks both build branches.

On Windows the installer fixture integration also compiles and executes a small
NSIS probe against the same path validation and diagnostic functions used in
the delivered installer. It checks fresh nonexistent roots, sibling paths,
case-insensitive equality, nested roots, trailing separators, and normalization
of `..`, without installing any payload or changing user registration. Missing
NSIS tooling on the Windows runner is an error, not a skipped test. This probe
checks lexical path separation, not filesystem aliases or junctions; the full
installer qualification remains mandatory.

### Installed Python/C++ MarketStore round trip

The installed Data Manager qualification starts with an empty Dukascopy root
and a MarketData directory containing only `instruments.local.json`. A normal
GUI synchronization uses a deterministic Node-format JSON response (only the
external Node invocation is replaced) under a real German numeric locale.
The real parser, Parquet writer, coverage database and MarketStore converter
must preserve all four timestamps, bid/ask prices and volumes and both M1
candles' bid/ask OHLC values and volume. The same synchronization is repeated; it must
not download or modify the raw data or instrument configuration again.
The installed C++ simulator then replays that exact Python-generated store
with the shipped demo EA: the input report must identify the disposable root,
store and provider, the result must complete, and four ticks and two M1 bars
must be processed. Release evidence must include every check. No real
provider data or network access is required by this qualification.
