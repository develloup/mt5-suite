# Workspace setup

<!-- release-review-required -->

> **Draft:** Review against the latest published stable release before publication.

The managed v1.1.0 installation separates binaries and the SDK from the
workspace containing user data, configuration, modules and results. The
workspace is shared by the native simulator and Python tools.

## Determine the active workspace

From the installed native simulator command, run:

```text
mt5sim-cpp --marketforge-paths
```

The output contains the real `root`, `market_data`, `experts`,
`indicators`, `libraries`, `output` and `logs` directories, plus
the bundled program and selected inference paths. Executing this diagnostic
initializes the managed runtime when necessary; it does not download data.

By default the managed user root is:

| Platform | Default root |
| --- | --- |
| Linux | `~/.marketforge` |
| Windows | `%LOCALAPPDATA%\MarketForge` (or the data directory selected during setup) |

Use the output rather than guessing from the program installation path.
On Windows the selected installer data root is registered for the installed
version.

## Workspace layout

```text
<user-root>/
├── Config/
├── Dukascopy/
├── HistData/
├── MarketData/
├── Experts/
├── Indicators/
├── Inferences/
├── Libraries/
│   └── Inference/
├── Models/
├── Orchestrations/
├── Files/
├── History/
├── Logs/
├── Reports/
├── Output/
├── Benchmark/
├── Runtime/
└── .venv/
```

Directories may initially be empty. `MarketData/` is the prepared MarketStore location; its existence alone does not mean that a catalog or converted
data is available.

| Directory | Meaning |
| --- | --- |
| `Dukascopy`, `HistData` | Raw provider archives, independent of conversion |
| `MarketData` | Converted tick/candle store and its catalog |
| `Experts`, `Indicators` | User-developed compatible native modules |
| `Libraries/Inference/<family>` | User-provided compatible inference dependencies |
| `Models`, `Orchestrations` | Locations for your own definitions and artifacts; not a delivery of project-private content |
| `Config`, `Runtime`, `History` | Configuration and managed application state |
| `Output`, `Reports`, `Logs` | Processing results, reports and diagnostics, according to tool configuration |
| `Benchmark` | Separate benchmark work area |
| `.venv` | Release- and profile-specific Python environments |

For example, logs have categories such as Simulator, DataManager, Download,
Conversion, Pipeline, Research, Orchestrator and Inference. Python setup
logs live under `Logs/Python`. Individual tools use their configured output
locations; an initialized directory does not guarantee every tool writes to it.

## Managed environment variables

The MarketForge Terminal sets the following paths for its own process and
child commands:

| Variable | Managed value |
| --- | --- |
| `MARKETFORGE_HOME` | Absolute workspace root |
| `MT5_ROOT` | Workspace root |
| `MT5_STORE` | `<root>/MarketData` |
| `MT5_MODELS_ROOT` | `<root>/Models` |
| `MT5_ORCHESTRATIONS_ROOT` | `<root>/Orchestrations` |
| `MT5_LOGS_ROOT` | `<root>/Logs` |
| `MT5_REPORTS_ROOT` | `<root>/Reports` |
| `MT5_OUTPUT_ROOT` | `<root>/Output` |
| `MT5_BENCHMARK_ROOT` | `<root>/Benchmark` |

These are application-scoped settings, not system-wide environment
modifications. For standalone command invocations, explicit CLI options
such as `--root-dir` and `--store-dir` can select a deliberate input or
output path as specified by that command.

Within MarketForge Terminal inspect the main paths.

Linux/Bash:

```bash
printf 'Root: %s\nStore: %s\n' "$MT5_ROOT" "$MT5_STORE"
```

Windows/cmd.exe:

```bat
echo Root: %MT5_ROOT%
echo Store: %MT5_STORE%
```

## Choosing a different workspace

For an explicit managed root, set an absolute `MARKETFORGE_HOME` before
launching the installed tool. A different root selects a different workspace;
it does not copy files, register a new Windows default or move an existing
Python environment.

Linux/Bash:

```bash
export MARKETFORGE_HOME="$HOME/MarketForgeData"
mt5sim-cpp --marketforge-paths
```

Windows/cmd.exe (using the desired installation's native command on PATH):

```bat
set "MARKETFORGE_HOME=D:\MarketForgeData"
mt5sim-cpp --marketforge-paths
```

Set up the Python environment for the new root if you want Python tools
there. Launch a new matching MarketForge Terminal from that environment;
do not mix values from a terminal already bound to another workspace.

## Configure data sources

If using an existing raw data archive, select its actual path in Data Manager
or supply it explicitly to the relevant CLI. The archive and the prepared
store must remain distinct. A conversion update reads the native layout
metadata and writes compatible prepared data; it is not a file copy.

See [Market Data](../market-data/index.md) for providers, instrument mapping,
availability and storage.
