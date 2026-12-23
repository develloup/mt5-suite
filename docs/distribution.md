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

The installed Windows Simulator shortcut targets `mt5sim-gui.exe` directly.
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

Installer verification now exercises a native-only install before Python setup,
validates the Windows PE GUI subsystem and native style plugin, opens a real
main window with the platform plugin, then checks the terminal's activated
venv and project paths. Inspect a packaged native runtime using
`mt5sim-gui --gui-probe` (it briefly opens and closes the main window);
the terminal provides `--check` on Linux and `-Check` on Windows for
noninteractive diagnostics. Real visual acceptance on a Windows desktop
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
Node.js/npm/npx are needed only for network downloads and are installed
separately. The existing managed per-user root and version-aware venv
selection remain unchanged.

Installer qualification runs tools/check_data_manager.py using the
installed venv, a disposable workspace and INI settings. It opens the
actual window with the Windows or XCB platform plugin, converts four
synthetic ticks into a new temporary V2 store, reads ticks and M1
candles back and verifies the refreshed inventory and the application icon.
The installer checks also verify the registered desktop/shortcut icon. No production data,
real broker/network request or persisted user's GUI settings are used.
The script is part of Suite verification, not the installed runtime.
