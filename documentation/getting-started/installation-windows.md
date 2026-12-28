# Windows installation

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The Windows distribution installs the native application, runtime libraries
and SDK for the current user. The installer does not need a global system-wide
PATH modification.

## 1. Start the installer

Use the verified release file:

```text
marketforge-v1.1.0-windows-x64-setup.exe
```

Open it interactively and proceed through the components and directory pages.

The main **Simulator, Inference und SDK** section is mandatory. Choose the
optional Python tooling and desktop or Start Menu shortcuts as required.
The Python option uses or configures a supported Python installation; Python
is not itself the native simulator runtime.

For native-only use, deselect Python tooling. It can be configured later
without reinstalling the simulator. The installer may offer installation of
a supported Python interpreter through Windows Package Manager if you choose
the optional interpreter installation and an appropriate interpreter is not
already available.

## 2. Select separate program and data directories

The default program directory is:

```text
%LOCALAPPDATA%\Programs\MarketForge\v1.1.0
```

The default data directory is:

```text
%LOCALAPPDATA%\MarketForge
```

Choose the data directory on the installer page named **MarketForge
Datenverzeichnis**. It may be a separate location with enough storage for
historical data. Keep it separate from the program directory; the installer
validates that relationship. The per-user installation records the selected
data root for this Suite version.

Existing files are not moved automatically when a new data directory is
selected. If you already have data, plan the migration and verify store
compatibility first.

## 3. Open the installed applications

Open the **MarketForge v1.1.0** Start Menu group.

| Shortcut | Purpose |
| --- | --- |
| Simulator | Open the native simulator directly |
| Data Manager | Open the Python/PyQt6 data-management GUI |
| MarketForge Terminal | Open cmd.exe with the active Suite environment |
| MarketForge Developer Terminal | Initialize the compatible SDK/compiler environment for C++ development |
| Python einrichten | Set up the managed Python tools |
| SDK / SDK Dokumentation | Inspect the installed SDK and its supplied documentation |
| Installation / Daten | Open program and user-data directories |

Shortcuts depend on the selected installer components. The simulator does not
activate Python. Data Manager and MarketForge Terminal require configured
Python tools.

If Python setup was omitted or failed, choose **Python einrichten** after
installing a supported interpreter. A Python setup failure does not by itself
mean that the native simulator installation failed.

## 4. Verify native tools without using Python

In an ordinary Command Prompt (cmd.exe), with the default program directory:

```bat
set "MF_BIN=%LOCALAPPDATA%\Programs\MarketForge\v1.1.0\bin"
"%MF_BIN%\mt5sim-cpp.exe" --version
"%MF_BIN%\mt5sim-cpp.exe" --marketforge-paths
```

If you selected a different application directory, adjust `MF_BIN`.
Use the emitted `root` and `market_data` values instead of assuming that
the data directory remained at its default.

## 5. Optional command-line setup

In cmd.exe, from the download directory, the installer also accepts a
native-only unattended installation:

```bat
marketforge-v1.1.0-windows-x64-setup.exe /S /NOPYTHON
```

For unattended installation always review the intended version, options and
data path first. An explicit `/DATAROOT="D:\MarketForge Data"` can select
a separate data directory. Interactive installation is recommended for the
first setup.

To configure Python later from the installed default location:

```bat
"%MF_BIN%\marketforge-python-setup.cmd" -Profile base
"%MF_BIN%\marketforge-python-doctor.cmd"
```

See [Python environment](python-environment.md) for detailed setup and
terminal behaviour. For C++ development, use the matching installed SDK and
the Developer Terminal rather than the ordinary Python Terminal.
