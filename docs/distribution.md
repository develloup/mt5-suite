# MarketForge Suite Distribution and Installers

The Suite assembles Linux and Windows distributions from artifacts of the validated Python and C++ builds. Packaging does not rebuild the underlying components. The common version and lock digest are checked before an installer is admitted to a release.

## GUI and Qt runtime

The native simulator GUI depends on Qt and the runtime modules selected by its build. Installer packaging and runtime checks preserve the Qt platform-plugin and shared-library lookup requirements. In headless environments, use the dedicated offscreen tests; a successful C++ compilation alone is insufficient to verify GUI runtime dependencies.

## Windows

The Suite produces a Windows installer containing the validated native executables, libraries and the required installable Python distributions. Version metadata is attached to executables and DLLs, while ABI compatibility remains governed by the individual components. Installation verification checks program launch and required runtime dependencies on a clean Windows runner.

## Linux

The Suite produces an Ubuntu `.deb` from the validated Linux artifacts. Native executable and library paths, Qt dependencies and Python environment setup are verified separately. Installed Python environments use supported Python versions and may need online access to resolve third-party dependencies; the end-user installer is not an entirely offline Python bundle.

## Managed MarketForge runtime (v1.1)

The Linux package exposes public native commands and Python tool launchers in
`/usr/bin`; the private native, Qt and Python setup payload lives in
`/usr/lib/marketforge`. Public native commands are relative symbolic links so
Qt's configuration and relative shared-library lookup remain intact. Windows
retains a versioned per-user program payload under
`%LOCALAPPDATA%/Programs/MarketForge/<version>`. No system installation is
performed by a local Suite build.

The `marketforge-runtime.layout` marker beside the packaged `bin` directory
selects managed mode. Normal development builds retain their existing defaults.
The installed native simulator initializes its own user runtime without Python:

- Linux: `~/.marketforge`
- Windows: `%LOCALAPPDATA%/MarketForge`
- Optional override: an absolute `MARKETFORGE_HOME`.

The user runtime contains Experts, Indicators, Libraries, MarketData, Models,
Files, Output, Reports, Logs, History, Config and Runtime. The Python setup
creates version/profile-specific virtual environments beneath `.venv` and
writes setup logs in `Logs/Python`. It selects the managed project paths in
its child processes, independently of inherited development settings.
Dukascopy's raw archive is external; initialization does not download any
data or create an empty Market Store catalog.

Bundled Experts and Indicators are available alongside user modules, without
copying over user files. Inference libraries remain separate per model family
under `Libraries/Inference/{lightgbm,xgboost,catboost,pytorch}` in the program
payload. The same directory structure is supported for user libraries. The
default family is LightGBM; set `MARKETFORGE_INFERENCE_BACKEND` to another
family, or select an explicit family-specific Libraries directory. Restart
the simulator before switching a loaded backend: these libraries have the
same public symbols and cannot safely be interchanged in a running process.

Inspect the installed native runtime without starting Python using:

```sh
mt5sim-cpp --marketforge-paths
```

The v1.0 installation layout is retained in historical build/verification
code. User files are independent of program replacement. The optional developer SDK is distributed separately; see [SDK setup](sdk.md).

## Native GUI and MarketForge Terminal

The installed Windows Simulator shortcuts (Desktop and Start Menu) target
`mt5sim-gui.exe` directly, with the installed `bin` directory as their working
directory. No CMD/PowerShell starter is generated or needed. The native runtime
selects the registered data root or an explicit `MARKETFORGE_HOME` override.
It uses the Windows GUI subsystem (no console window) with the pinned Qt
native Windows style plugin. Explicit Qt style overrides are respected.
Linux keeps the desktop's Qt style. Neither GUI launcher executes Python or
activates a virtual environment.

In Windows Setup, deselect Python tools for a native-only installation
(or pass `/S /NOPYTHON` for unattended setup). Linux declares Python tooling
as a recommended dependency, not a requirement for the native simulator.
Python setup can be performed separately at any time.

Start **MarketForge Terminal** from the desktop application menu (Linux)
or the versioned Start Menu group (Windows). The Linux command is also
available as `marketforge-terminal`; the Windows starter is
`marketforge-terminal.cmd`. Both select the active venv belonging to the
installed version and lock, set its PATH and VIRTUAL_ENV, and start in
the managed user directory with MT5_ROOT, MT5_STORE and MT5_MODELS_ROOT
configured. They do not mutate global environment variables or run user
shell startup scripts. Linux uses Bash; Windows uses cmd.exe.
If Python tools have not been set up, run MarketForge Python Setup first.
Terminal launch never installs packages automatically.

The terminal is bound to the exact installation directory recorded in the
selected venv. The venv's executable directory comes first on PATH, followed
by the installed native `bin` directory. Known foreign development/venv/Conda
directories, relative/empty PATH entries, inherited MT5/MT5SIM development
settings, Python/Node/npm/Qt injection variables and old compiler/SDK overrides
are discarded. Other absolute system tool paths remain available (for example
Git or CMake). This is an application-scoped shell, not a system-wide change
and not a security sandbox. An explicit `MARKETFORGE_HOME` still selects the
data directory; the private downloader's installation directory is separate.

The Windows Developer Terminal initializes MSVC again and uses the installed
SDK, then restores the selected venv and MarketForge bin at the front of PATH.
The private Node binary is not exported on PATH, nor are npm or npx provided
by MarketForge. Common resolves the exact bundled JavaScript CLI internally.
Any separately installed system Node/npm tools remain ordinary system tools,
not dependencies of MarketForge.

Installer verification now exercises a native-only install before Python setup,
validates the Windows PE GUI subsystem and native style plugin, opens a real
main window with the platform plugin, then checks the terminal's activated
venv and project paths. Inspect a packaged native runtime using
`mt5sim-gui --gui-probe` (it briefly opens and closes the main window);
the terminal provides `--check` on Linux and `-Check` on Windows for
noninteractive diagnostics. The check runs in the same shell family, verifies
every installed Python entry point and the native executables, and resolves
private Dukascopy paths through the installed Common package. Real visual
acceptance on a Windows desktop
remains a separate release check.

## Updating and removing installations

Installer verification covers initial installation, reinstall and uninstall. An upgrade test is performed only when `verification.upgrade_from` identifies a supported previous release. Upgrade behavior must not be inferred from successful fresh installation tests.

## DSL configuration assets

The PISL/ORSL-generated configuration ZIP is a separate release artifact and does not modify the existing installer layout. See [DSL configuration build](dsl-build-and-release.md) for the generated YAML hierarchy and integrity manifest.

## Local validation

```bash
python -I tools/marketforge.py validate
python -I -m unittest discover -s tests -v
```

Installer packaging and native runtime verification require the toolchains and environments described in [C++ CI](cpp-build.md) and [Suite verification](verification.md).

## Python MarketForge Data Manager (v1.2)

If the Common-Python wheel exports `mt5-data-manager`, the existing
console-script packaging adds its version-aware launcher. The DEB
additionally registers MarketForge Data Manager in the desktop menu;
Windows Setup registers Data Manager in the versioned Start Menu and
removes its shortcut on uninstall. The DEB extracts the SVG from the
validated Common-Python wheel (DM10) and registers it in the hicolor apps
directory. Windows Setup delivers a multi-resolution ICO derived from the
same SVG and assigns it to the Start Menu shortcut. Both icon paths are
removed with the application. Neither icon is installed if the wheel does
not export the Data Manager command.

The SVG is maintained only in Common-Python. If it changes, regenerate
the checked-in Windows ICO and source SHA-256 using Inkscape on a developer
machine, then commit both generated files in the Suite:

```bash
python tools/generate_data_manager_ico.py ../mt5-trading-common-py/src/mt5_trading_common/market_data_manager/gui/icons/mt5-data-manager.svg
```

The Windows packaging step rejects an ICO whose recorded SVG digest does
not match the selected wheel (line endings normalized to LF); no Inkscape, PyQt or additional dependencies
are required on the installer packaging runner. The shortcut invokes the normal
Python command wrapper, not the native simulator executable. If Python
tools were omitted, run MarketForge Python Setup before starting it.
No new independent Python installation, runner, or global PATH change
is needed. The GUI uses the PyQt6 dependency of Common-Python and its
available platform styles, not the simulator's bundled C++ Qt runtime.

Use Settings to select the native provider archive, or start the command
from MarketForge Terminal with explicit --native-dir and --store-dir.
Standalone/development Python installations may use Node.js/npm/npx for
network downloads. The managed Suite uses the private runtime below. The existing managed per-user root and version-aware venv
selection remain unchanged.

Installer qualification runs tools/check_data_manager.py using the
installed venv, a disposable workspace and INI settings. It opens the
actual window with the Windows or XCB platform plugin, converts four
synthetic ticks into a new temporary V2 store, reads ticks and M1
candles back and verifies the refreshed inventory and the application icon.
The installer checks also verify the registered desktop/shortcut icon. No production data,
real broker/network request or persisted user's GUI settings are used.
The script is part of Suite verification, not the installed runtime.

### Private Node.js runtime (P38c1)

Managed Linux and Windows x64 installers include the exact Node.js executable
from the version and platform SHA-256 values in `build.node_runtime` of the
frozen Suite lock. Node is installed below the program directory, not the
user workspace:

- Linux: `/usr/lib/marketforge/runtime/node/node`
- Windows: `<installation>/runtime/node/node.exe`

The matched upstream `LICENSE` and `runtime.json` (archive and installed file
identities) are delivered beside the executable. No public node/npm/npx
command, global PATH modification, MSI, system package or user-side Node
installation is performed by this packaging step. The private executable is used by the bundled Dukascopy downloader (P38c2).

The installer packaging job retrieves the official versioned archive and
checks the pinned SHA-256 before extraction or execution. To package locally
without downloading the archive during the build, supply
`tools/package_suite.py --node-archive /path/to/official-archive` alongside the
usual options. The same lock, archive checksum and native executable probe
are mandatory. Packaging runs on the target operating system.

### Private Dukascopy downloader (P38c2)

`runtime/dukascopy` contains the exact version set by `build.dukascopy_node`,
its package.json, package-lock.json, production node_modules and runtime.json
describing the CLI entry point. The packaging runner uses the npm JS CLI
from the verified Node archive (build only), with scripts, bin links and
audit/funding calls disabled. It installs with npm ci and verifies the CLI's
help output. npm and npx are not exported or shipped as separate commands.
The Linux release controller resolves the transitive npm v3 lock once using
the verified private Node archive and stores the complete graph plus canonical
SHA-256 in `dukascopy_lock` in the Suite lock. Draft resume and stable
promotion retain it unchanged. An explicitly selected earlier RC
(`reuse_from_release_id`) of the same version can provide its verified graph
when both Node archive pins and the downloader version match. A previous RC
without the graph cannot provide reuse. Packaging never resolves versions;
`--dukascopy-lock /path/to/package-lock.json` only asserts equality with the
frozen graph. npm ci may still fetch the SHA-512-pinned registry tarballs.
No npm dependency resolution or download occurs at application startup.

Both installers retain `package-lock.json`, `licenses.json` and
`SHA256SUMS.json` (all regular files before the runtime metadata/inventory
itself). Packaging reports retain these as `dukascopy-*.json` with SHA-256
in the runtime summary. License declarations and shipped license/notice
files are inventoried, including their SHA-256; optional missing packages
are recorded. Packages lacking a declaration or notice file are flagged for
review, not asserted to be license compliant.

All managed CLI, GUI and terminal launchers hand the absolute installation
directory to Common through `MARKETFORGE_INSTALL_ROOT` (distinct from the
user data root); the venv marker also carries it for direct entrypoint
invocations. Common runs the bundled Node executable and selected JS CLI
using explicit paths, without shell, npm, npx or package download.
A missing or incompatible private runtime is an error, never a global
fallback. Standalone/development installs retain the previous npx route.


### Managed command-line entry points (P38e)

Every installed Python console script is available under its original command
name in the MarketForge Terminal and as a public launcher in the installation
bin directory (also linked from `/usr/bin` on Linux). For example:

```sh
mt5-download-dukascopy-ticks --help
mt5-update-dukascopy-ticks --help
mt5-convert --help
```

Outside the terminal, the managed public launcher selects the venv for the
installation's version and lock, verifies the installation marker, and runs
the exact wheel entry point under isolated Python. Its distribution version
and embedded build identity must match the installed Suite lock. It does not
search for a foreign venv, install Python packages, run npm/npx, or switch the
caller's working directory. Relative command arguments retain their usual
meaning. Arguments, including an explicit `--` separator, are preserved.

On Linux the public wrapper hands off to the selected venv interpreter. On
Windows each managed command has a console-subsystem `.exe` launcher with no
PowerShell or CMD intermediary. The existing `.cmd` names remain compatibility
shims; prefer the executable when invoking from another program, especially
for arguments containing quotes or shell metacharacters. The normal Windows
Data Manager desktop shortcut still uses the separate windowed GUI launcher.
A foreign or missing environment pointer is an error. CLI launchers use the
same workspace and PATH isolation as the Terminal, including the private
Dukascopy root; ordinary system tools remain available. On Windows the
Data Manager CLI also avoids adding the simulator's native Qt DLL directory
to the Python GUI PATH.

### Windows integration and diagnostics (P38f)

The managed GUI and CLI launchers share the Windows data-root and interpreter
selection contract: explicit MARKETFORGE_HOME override, then the 64-bit
per-user uninstall registration, then the default local application data root.
Both reject foreign environment identities and redirected pointer, venv marker
or interpreter paths. The Data Manager uses pythonw.exe and the same isolated
own-wheel entry-point validation as the managed CLI; the native Simulator's Qt
DLL directory is excluded from its PATH.

On Windows, run from the installation's bin directory (or specify its full
path):
```powershell
.\marketforge-python-doctor.cmd
```
On Linux use `marketforge-python-doctor`. The doctor is read-only and reports
the installation and data directories, selected environment, configuration
status (not_configured, invalid, configured), and availability of external
runtime paths. It does not install Python, execute Node/npm, validate every
installed dependency or contact a download provider. For setup use
`marketforge-python-setup` separately.
