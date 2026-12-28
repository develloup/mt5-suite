# Verify the installation

Perform native and Python checks separately. A failure in Python setup does
not necessarily prevent native simulation, and a working simulator does not
prove that Python dependencies are ready.

## Native checks

On Linux or in an installed Windows MarketForge Terminal:

```text
mt5sim-cpp --version
mt5sim-cpp --help
mt5sim-cpp --marketforge-paths
mt5-inference-cli --library <absolute-path-to-inference-library> --info
```

For a native-only Windows installation use the full executable path as
shown in [Windows installation](installation-windows.md).

| Check | Expected observation |
| --- | --- |
| Suite version | v1.1.0 release identity, not an earlier release or RC |
| CLI help | Commands and options are printed |
| Path report | The expected managed root and corresponding data and program directories |
| Inference info | ABI 1 and the expected compiled model family are printed |

Replace the placeholder inference library path with the selected backend
from the [inference quick start](../inference/quick-start.md).
Quote paths containing spaces. The CLI requires an explicit library;
its bare help invocation reports usage rather than validating an installed backend.

A store directory can be empty in a fresh installation. These checks do
not require a model or historical tick data.

On a graphical desktop launch the GUI normally. For an automated startup
probe use:

```text
mt5sim-gui --gui-probe
```

This opens the main window briefly and closes it. It is not a complete
visual acceptance or backtest. The GUI needs a functioning Qt graphical
platform environment.

## Python environment checks

Run the doctor for the selected installation (see Linux and Windows setup
pages). Then open MarketForge Terminal and check:

```text
python --version
python -m pip check
mt5-data-manager --version
mt5-convert --version
mt5-research --version
mt5-model-check --version
mt5-compile-pisl --version
mt5-run-pipeline --version
mt5-compile-orsl --version
mt5-orchestrate --version
```

For the packaged CLI wrappers, version output identifies the Suite
distribution. A version from an unrelated checkout or foreign venv is
a warning that the wrong command was selected.

The built-in terminal probe additionally checks command resolution, the
selected environment and layout.

Linux, from an ordinary shell:

```bash
marketforge-terminal --check
```

Windows, from cmd.exe with the default installed path:

```bat
"%LOCALAPPDATA%\Programs\MarketForge\v1.1.0\bin\marketforge-terminal.cmd" -Check
```

Adjust the program path for a custom installation. These checks do not
download historical data or execute a research strategy.

## Check the Data Manager

Open MarketForge Data Manager from the desktop or Start Menu shortcut, or
run `mt5-data-manager` inside MarketForge Terminal. Confirm the application
opens and the Native data and MarketStore paths match the intended workspace.

Data Manager is a Python application. It needs the configured managed
environment even though the simulator GUI does not.

## What to do when a check fails

| Symptom | First action |
| --- | --- |
| Command not found | Check the selected release and application path; on Windows use its Terminal or full path. |
| Wrong version returned | Close a foreign shell or venv and open the intended Suite Terminal. |
| Native GUI cannot open | Check native runtime/Qt errors and local desktop environment. |
| Python tools not configured | Run the managed setup for the selected version as the normal user. |
| Python dependency error | Examine `Logs/Python` and doctor output; do not install arbitrary versions into the managed venv. |
| Data Manager opens but the store is empty | Confirm the native archive and store paths, then download and convert a bounded date range. |
| Download provider unavailable | Check connectivity, symbol availability and the provider response. |
| Simulator cannot load an EA | Check the installed native SDK/ABI, EA path and required library dependencies. |

Once the environment is verified, use [Quick start](quick-start.md).
