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

### Windows Data Manager launch (P38a)

Desktop and Start Menu shortcuts use `bin/marketforge-data-manager-gui.exe`,
compiled as a Windows GUI-subsystem executable with the Windows .NET Framework
4.x C# compiler. It reads the registered (or explicitly overridden) user root
and UTF-8 venv pointer without CMD, PowerShell or console codepage conversion,
then launches the selected `pythonw.exe`. No system Python discovery or setup
is performed on GUI startup. The bootstrap checks the installed lock and venv
identity, dispatches the installed Data Manager entry point and logs startup
and Python exceptions to `Logs/DataManager/launcher-*.log`. Errors are shown
in a dialog with the log path; `--check` is a noninteractive qualification
probe. The normal `mt5-data-manager.cmd` console command remains available.
The shared Windows preflight compiles and runs the same GUI launcher against a
fixture venv with Unicode paths, and checks localized `chcp` parsing. Final
installation qualification additionally runs its probe against the actual
installed Common package and retains the existing visible-GUI/data-roundtrip
qualification. Download subprocess handling and the Node runtime are separate
changes; this check does not exercise external network access.

### Windows native Simulator launch (P38b)

Both installed Simulator shortcuts must target the native `bin/mt5sim-gui.exe`
with no arguments and the installed `bin` working directory. The old
`marketforge-simulator.cmd` is no longer packaged and is removed when
reinstalling an earlier managed RC of the same version. Terminal launchers
and the Python Data Manager GUI launcher are unchanged.

The release runner inspects both actual shortcuts via WScript.Shell, checks
the GUI PE subsystem and deployed native Qt style, then directly invokes
`--gui-probe` with the shortcut working directory and a system-only-plus-bin
PATH, without Python setup, console suppression flags or a launcher-supplied
`MARKETFORGE_HOME`. The real MainWindow probe also runs after installation
with a non-default registered Unicode data root. The accompanying native CLI
path check verifies that root independently; it is not a GUI path readout.
Both GUI probes must show a native Windows style and a window before release
qualification succeeds. An interactive click and visual check for console
flash on Windows remains part of manual acceptance.

### Private Node.js provisioning (P38c1)

The current manifest pins Node.js 24.24.0 LTS; the original Linux x64 tar.xz
and Windows x64 ZIP SHA-256 values are taken from the upstream release's
[SHASUMS](https://nodejs.org/en/blog/release/v24.24.0#shasums).
Installer packaging accepts only the version/platform archive defined by the
frozen lock, never an ambient Node executable. It reads two regular archive
members (the executable and license), rejects ambiguous, missing or linked
members, and probes the resulting absolute executable with a clean environment
for the exact version, platform and x64 architecture. The package inventory
includes all three private runtime files. Fixture tests cover both formats,
invalid archive and executable identities, and private placement in an actual
DEB without exporting node/npm/npx. The test fixtures do not fetch Node.
The later P38c4 release qualification will exercise the real installed
downloader without a global Node installation.

### Private Dukascopy provisioning (P38c2)

Package fixture tests cover extraction of the build-only npm CLI from both
Node archive formats, explicit private Node invocation and project-local npm
configuration, rejection of foreign/unpinned npm lock entries and installation
of the full dependency tree into the private payload. npm ci must not modify
the selected package-lock. The actual installer build probes the selected
Dukascopy JavaScript CLI with --help. Common tests exercise direct invocation,
error without fallback, Unicode paths, and the installation marker.
The complete immutable transitive lock and release reuse contract are added
in P38c3, followed by installed-runtime qualification in P38c4.

### Frozen Dukascopy graph (P38c3)

The controller freezes the npm graph before storing the release lock.
Tests verify canonical SHA-256, registry and SHA-512 pins, no re-resolution
on packaging or draft resume, and graph reuse with unchanged runtime pins.
Packaging reports include the lock, license inventory and file inventory;
installer verification binds these reports to the frozen graph. Fixtures
exercise both platform archive layouts without accessing npm. Actual npm
resolution and CLI behavior are verified by the release build and P38c4.


### Installed private Dukascopy qualification (P38c4)

For each required installer phase (native-only, fresh installation, reinstall,
upgrade when configured, and the Windows custom-data-root installation), the
qualification checks the installed Node binary, its license, downloader
package-lock, license inventory and file inventory against the installer
packaging evidence. The actual private binary must report the locked Node
version, correct platform and x64 architecture, and run the actual bundled
Dukascopy JavaScript CLI with `--help`. The process uses an empty disposable
PATH and removes inherited NODE_/NPM_ variables; no system Node/npm/npx is used.
The private runtime is not exported in the public bin directory.

The fresh and upgrade Python installations additionally execute
`tools/check_dukascopy.py` using the installed isolated venv. The probe verifies
that Common resolves the private CLI from the venv marker without an
installation-root environment override. It tests rejection of a mismatched
package version, foreign npx override, missing Node, missing CLI, and a
nonzero child exit. A separate disposable runtime shadow uses the real
installed Node executable and a deterministic JavaScript fixture in place
of the provider CLI, with no mocked child process. It exercises Common's
normal downloader, including argument delivery, Unicode paths, injection
variable filtering, exact tick/volume conversion, Parquet, SQLite day
coverage and idempotent resynchronization. The real provider CLI is not
modified; no live Dukascopy request or registry access is involved.

Both runtime identity and per-phase probe evidence are mandatory for release
assembly/approval when the frozen Dukascopy graph is enabled. Earlier releases
without such a graph retain their existing qualification contract.


### Terminal isolation and command qualification (P38d)

The installed `terminal_probe.py` is executed from the same Bash/cmd shell
family as normal terminal startup. The verification injects foreign Python,
Conda, MT5SIM, SDK, Node/npm and Qt settings plus a foreign PATH directory.
The probe must observe the selected venv and installed native bin first,
no foreign PATH directory, only the managed MT5 workspace variables, and
the isolated Python interpreter. All installed console-script names must
resolve to the selected venv; native simulator and inference CLI commands
must resolve to the installed native bin. It also checks the configured
private Node/JavaScript pair through installed Common, without exporting
Node or making a provider request. A foreign installation marker blocks
startup.

Fresh and upgraded installations capture separate terminal reports; Windows
also captures the initialized Developer Terminal and its actual MSVC
compile/link/execute probe. Release assembly treats these reports as
mandatory when the frozen Dukascopy graph is present and validates Windows
paths lexically even on the Linux release controller. The actual interactive
desktop experience is still a manual acceptance check. No global
environment or shell startup files are modified.


### Installed CLI dispatch (P38e)

The platform preflight creates a real isolated venv with a small deterministic
console-script distribution and embedded build identity; it does not install
dependencies or contact a provider. The generated public launcher must
preserve Unicode, spaces, empty arguments, literal quotes, backslashes,
shell metacharacters, the explicit `--` separator, the caller's working
directory, stdout/stderr and the entry point's exit code. Missing/foreign
pointers, an incorrect installation marker and mismatched installed wheel
identity must fail. On a Windows runner the actual console PE launcher is
compiled and executed, including a compatibility CMD smoke test. Linux
uses the real relocatable public symlink and replaces the bootstrap process
with the selected isolated venv interpreter.

For both fresh and upgraded installers the release qualification invokes
`--version` and `--help` for every own CLI through the delivered public
launcher, with deliberately foreign development settings, from a disposable
caller directory. It exercises missing and escaped venv pointers using a
separate data root without modifying the installed environment. Windows
also verifies the compatibility CMD version call. Each phase's exact entry
point set, version, launcher identity and successful checks are mandatory
in final release evidence for the frozen Dukascopy baseline. Live provider
download qualification remains outside these deterministic checks.

### Registered Windows Python integration (P38f)

The native GUI and console launchers compile the same C# selection code. The
windowed launcher also checks the configured own-wheel identity before loading
the entry point, retains its diagnostic log and requires isolated pythonw.exe.
The installed Python doctor is called via its delivered CMD wrapper after
fresh setup and after upgrade (when applicable). Its reported path, pointer,
baseline and selected environment are compared with the installation and
Terminal probe. Its operation does not change the selected environment.

The separate native-only installation with a registered Unicode custom data
root runs the doctor, CLI, GUI (if delivered) and Terminal without an explicit
data-root environment override. The doctor must select the custom root and
report no configured Python; the other launchers must reject missing setup
rather than fall back to the previous default-root venv. This deliberately
does not install a third full set of Python dependencies for the custom-root
probe. The regular fresh/upgrade phases exercise real configured environments.
The release controller requires these Windows doctor reports when the frozen
Dukascopy graph is enabled.


### Immutable installed Developer Terminal probe (P38h)

The Developer Terminal probe executes the delivered helper source using
`runpy.run_path`, not a bytecode-caching module loader. The program directory
must remain identical to the packaged SHA-256 inventory after Python/terminal
qualification and before any reinstall or uninstall. The regression executes
the real shipped probe without MSVC and compares the entire fixture payload
against its original inventory; the compiler test remains separate.
