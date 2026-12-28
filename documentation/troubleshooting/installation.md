# Installation and runtime

## 1. Check the selected release and root

The native applications and the managed Python tools are separate runtime layers. Check them independently. A working simulator does not prove that the Python environment is ready; a failed Python setup does not imply a native SDK problem.

Run these in the selected installation's terminal:

```text
mt5sim-cpp --version
mt5sim-cpp --help
mt5sim-cpp --marketforge-paths
```

The path report identifies the actual user workspace, MarketStore, Expert Advisor, Indicator and library directories. On Linux the default user root is `~/.marketforge`; on Windows it is the installation's chosen data root, normally under `%LOCALAPPDATA%/MarketForge`.

Check which executable is being used if the result is unexpected.

Linux:

```bash
type -a mt5sim-cpp mt5-convert python
printf 'Root=%s\nStore=%s\n' "$MT5_ROOT" "$MT5_STORE"
```

Windows cmd.exe:

```bat
where mt5sim-cpp
where mt5-convert
where python
echo %MT5_ROOT%
echo %MT5_STORE%
```

A foreign executable earlier on PATH or a shell still bound to another Python environment can explain otherwise contradictory results. Close that shell and open the intended release's terminal; do not copy executables between installation directories.

## 2. Verify Python

In MarketForge Terminal:

```text
python --version
python -m pip check
mt5-data-manager --version
mt5-convert --version
mt5-research --version
mt5-model-check --version
mt5-run-pipeline --version
mt5-orchestrate --version
```

For the selected installation, run its environment doctor as described in [managed Python environment](../getting-started/python-environment.md). Linux:

```bash
marketforge-python-doctor
marketforge-terminal --check
```

On Windows use the installed doctor/Terminal shortcuts or CMD launchers. See [installation verification](../getting-started/verification.md) for paths and options.

| Symptom | Inspection | Next action |
| --- | --- | --- |
| Command not found | Terminal setup, executable resolution, installation version | Enter the correct managed Terminal; configure Python for this release if needed |
| `ModuleNotFoundError` | Interpreter, selected profile, installation log | Determine which mandatory or optional dependency is absent; use the supported setup procedure |
| Failed dependency resolution | First setup error, Python version, platform, network and free disk space | Correct the prerequisite and repeat managed setup |
| Backend import failure only | Actual model library, profile and platform | Select compatible supported profile/dependency; do not replace unrelated packages |
| Setup cannot write | Actual workspace permissions and free space | Use the intended writable user root; run setup as normal user |
| Different version from a Python command | Launcher resolution and active venv | Switch to the installation's managed terminal |
| Dukascopy CLI fails before download | Node/npm runtime and package access | Inspect its specific error and setup; follow the Dukascopy guide |

Both profiles include the five first-party packages. Full adds declared dependencies; it does not automatically install every external service, proprietary terminal or provider-specific integration. Re-run setup for the required supported profile instead of manually upgrading the environment.

## 3. Diagnose GUI startup

The simulator GUI is native Qt; Data Manager is a Python application that additionally requires its Python environment. Distinguish application startup from empty input data.

```text
mt5sim-gui --gui-probe
mt5-data-manager
```

The first command is a brief GUI startup probe; a usable graphical desktop environment is still required. Capture diagnostics in the terminal if normal shortcuts disappear without showing an error.

| Observation | Check |
| --- | --- |
| Both GUIs fail to open | Desktop/display environment and native graphical runtime |
| Simulator opens, Data Manager fails | Managed Python/Qt dependencies and launcher diagnostics |
| Data Manager opens, no instruments | Correct native/store paths and coverage; see [market data](data-simulation.md) |
| Simulator opens, own module cannot load | [Native user programs](native-programs.md), not Python setup |
| Window opens then closes during GUI probe | Expected for a successful probe; check its exit status |
| Desktop shortcut launches a different workspace | Actual selected release and resolved root; choose the appropriate installed launcher |

Do not treat a headless GUI failure as a failure of a CLI backtest. The GUI probe does not run a strategy or test the contents of the MarketStore.

## 4. Check external/native dependencies

A native program may exist on disk but fail to load because a transitive dependency is missing, the architecture is wrong or its ABI differs. First check native simulator and inference library identity, then inspect declared dependencies with operating-system tools.

For user-built Linux modules from a trusted source, inspect file format and linked dependencies (replace the example path):

```bash
file ./my_ea.so
ldd ./my_ea.so
```

On Windows, the compatible SDK developer terminal can provide `dumpbin /DEPENDENTS` for a trusted DLL. This does not prove that all runtime searches resolve correctly. Refer to [SDK dependencies](../sdk/dependencies.md) and [inference deployment](../inference/deployment.md).

Keep libraries belonging to the matching release and backend together. Do not download random DLLs or change global search paths to mask incompatible modules.

## 5. Updating/reinstalling is a separate operation

Back up user data before any repair that replaces an installation or changes its workspace. If native checks fail for a verified installation, follow [updating and uninstalling](../getting-started/maintenance.md). Keep historical data, user program source, model definitions and report evidence independent of the application binaries.

Record the first error from setup/doctor and any relevant logs under the resolved workspace's `Logs/Python` before reporting an issue.
